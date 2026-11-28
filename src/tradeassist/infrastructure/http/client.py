"""Polite GET client: allow-list -> breaker -> per-host pacing -> retries with backoff.

Retries only on timeouts/transport errors, 429 and 5xx (honouring ``Retry-After``). Other
4xx responses are returned to the caller unchanged. Conditional GETs (ETag /
Last-Modified) keep repeated RSS polls cheap for the origin.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit

import httpx
import structlog

from tradeassist.core.clock import Clock
from tradeassist.infrastructure.http.hosts import HostPolicy
from tradeassist.infrastructure.http.resilience import (
    CircuitBreaker,
    CircuitOpenError,
    MinIntervalLimiter,
)

log = structlog.get_logger(__name__)
USER_AGENT = "TradeAssist/0.1 (personal-use feed reader; polite polling)"
DEFAULT_INTERVALS_S: Mapping[str, float] = {
    "nsearchives.nseindia.com": 1.0,
    "www.bseindia.com": 1.0,
    "beta.bseindia.com": 1.0,
    "api.upstox.com": 0.1,
}
FALLBACK_INTERVAL_S = 1.0


class FetchError(RuntimeError):
    def __init__(self, url: str, reason: str) -> None:
        super().__init__(f"{url}: {reason}")
        self.url = url
        self.reason = reason


@dataclass(frozen=True, slots=True)
class FetchResult:
    url: str
    status: int
    content: bytes
    etag: str | None
    last_modified: str | None
    fetched_at: datetime
    attempts: int

    @property
    def not_modified(self) -> bool:
        return self.status == 304

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


def _retry_after_s(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After", "")
    return float(value) if value.strip().isdigit() else None


class PoliteHttpClient:
    def __init__(
        self,
        clock: Clock,
        client: httpx.AsyncClient,
        *,
        intervals_s: Mapping[str, float] = DEFAULT_INTERVALS_S,
        max_attempts: int = 4,
        base_backoff_s: float = 1.0,
        max_backoff_s: float = 30.0,
        rng: random.Random | None = None,
        policy: HostPolicy | None = None,
    ) -> None:
        self._clock = clock
        self._client = client
        self._intervals = dict(intervals_s)
        self._max_attempts = max_attempts
        self._base = base_backoff_s
        self._cap = max_backoff_s
        self._rng = rng or random.Random()  # noqa: S311 - jitter, not security
        self._policy = policy or HostPolicy()
        self._limiters: dict[str, MinIntervalLimiter] = {}
        self._breakers: dict[str, CircuitBreaker] = {}

    def breaker(self, host: str) -> CircuitBreaker:
        if host not in self._breakers:
            self._breakers[host] = CircuitBreaker(self._clock)
        return self._breakers[host]

    def _limiter(self, host: str) -> MinIntervalLimiter:
        if host not in self._limiters:
            interval = self._intervals.get(host, FALLBACK_INTERVAL_S)
            self._limiters[host] = MinIntervalLimiter(self._clock, interval)
        return self._limiters[host]

    def _backoff_s(self, attempt: int, retry_after: float | None) -> float:
        delay = min(self._cap, self._base * 2 ** (attempt - 1))
        delay = self._rng.uniform(delay / 2, delay)  # "equal jitter"
        return min(self._cap, max(delay, retry_after or 0.0))

    async def get(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> FetchResult:
        request_headers = dict(headers or {})
        if etag:
            request_headers["If-None-Match"] = etag
        if last_modified:
            request_headers["If-Modified-Since"] = last_modified
        return await self._request("GET", url, request_headers, None, self._max_attempts)

    async def post_json(
        self,
        url: str,
        body: object,
        *,
        headers: Mapping[str, str] | None = None,
        max_attempts: int | None = None,
        timeout_s: float | None = None,
    ) -> FetchResult:
        """POST a JSON body. LLM callers pass ``max_attempts=1`` and fail over to the next
        provider instead of waiting out a 429."""
        return await self._request(
            "POST", url, dict(headers or {}), body, max_attempts or self._max_attempts, timeout_s
        )

    async def _request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: object | None,
        max_attempts: int,
        timeout_s: float | None = None,
    ) -> FetchResult:
        self._policy.check(url)
        host = (urlsplit(url).hostname or "").lower()
        breaker = self.breaker(host)
        request_headers = {"User-Agent": USER_AGENT, **headers}
        reason = "no attempt made"
        for attempt in range(1, max_attempts + 1):
            try:
                breaker.before_call()
            except CircuitOpenError as exc:
                raise FetchError(url, f"circuit open for {host}") from exc
            await self._limiter(host).acquire()
            retry_after: float | None = None
            try:
                response = await self._client.request(
                    method,
                    url,
                    headers=request_headers,
                    json=body,
                    timeout=timeout_s if timeout_s is not None else httpx.USE_CLIENT_DEFAULT,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                reason = type(exc).__name__
                breaker.record_failure()
            else:
                if response.status_code == 429 or response.status_code >= 500:
                    reason = f"HTTP {response.status_code}"
                    retry_after = _retry_after_s(response)
                    breaker.record_failure()
                else:
                    breaker.record_success()
                    return FetchResult(
                        url=url,
                        status=response.status_code,
                        content=response.content,
                        etag=response.headers.get("ETag"),
                        last_modified=response.headers.get("Last-Modified"),
                        fetched_at=self._clock.now_utc(),
                        attempts=attempt,
                    )
            if attempt < max_attempts:
                delay = self._backoff_s(attempt, retry_after)
                log.warning("http_retry", host=host, attempt=attempt, reason=reason, delay_s=delay)
                await self._clock.sleep(delay)
        raise FetchError(url, f"gave up after {max_attempts} attempts ({reason})")
