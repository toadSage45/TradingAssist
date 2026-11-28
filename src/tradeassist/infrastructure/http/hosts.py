"""Host allow-list (D15 = a). Enforced at the httpx transport, so every client built with
``make_async_client`` refuses non-compliant URLs before any byte leaves the process.

NSE's website (``www.nseindia.com``, incl. ``/api/*``) and BSE's ``api.bseindia.com`` are
forbidden by their terms of use. Only published archives, official RSS feeds, the links
those feeds point to, broker APIs and our own alerting/LLM providers are allowed.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

FORBIDDEN_HOSTS = frozenset({"www.nseindia.com", "nseindia.com", "api.bseindia.com"})


@dataclass(frozen=True, slots=True)
class HostRule:
    host: str
    path_prefixes: tuple[str, ...] = ("/",)  # compared case-insensitively

    def allows(self, host: str, path: str) -> bool:
        lowered = path.lower()
        return host == self.host and any(lowered.startswith(p.lower()) for p in self.path_prefixes)


DEFAULT_RULES: tuple[HostRule, ...] = (
    # NSE published files and RSS (content/RSS, content/fo, content/equities, corporate/*)
    HostRule("nsearchives.nseindia.com", ("/content/", "/corporate/", "/archives/")),
    # BSE official RSS feeds and the attachments they link to
    HostRule("www.bseindia.com", ("/data/xml/", "/xml-data/corpfiling/")),
    HostRule("beta.bseindia.com", ("/data/xml/",)),
    # Broker APIs and instrument files
    HostRule("api.upstox.com"),
    HostRule("assets.upstox.com", ("/market-quote/instruments/",)),
    HostRule("public.fyers.in", ("/sym_details/",)),
    HostRule("images.dhan.co", ("/api-data/",)),
    # LLM providers (free tiers) and local Ollama
    HostRule("api.groq.com"),
    HostRule("generativelanguage.googleapis.com"),
    HostRule("127.0.0.1"),
    HostRule("localhost"),
    # Alerting / dead-man's switch
    HostRule("api.telegram.org"),
    HostRule("hc-ping.com"),
)


class DisallowedHostError(PermissionError):
    """A request to a host or path outside the compliance allow-list."""


class HostPolicy:
    def __init__(self, rules: Iterable[HostRule] = DEFAULT_RULES) -> None:
        self._rules = tuple(rules)

    def check(self, url: str) -> None:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        if host in FORBIDDEN_HOSTS:
            raise DisallowedHostError(f"{host} is forbidden by its terms of use: {url}")
        if parts.scheme not in ("https", "http"):
            raise DisallowedHostError(f"unsupported scheme in {url}")
        if parts.scheme == "http" and host not in ("127.0.0.1", "localhost"):
            raise DisallowedHostError(f"plain http only for localhost: {url}")
        if not any(rule.allows(host, parts.path or "/") for rule in self._rules):
            raise DisallowedHostError(f"{host}{parts.path} is not on the allow-list")


class AllowListTransport(httpx.AsyncBaseTransport):
    """Wraps a transport and refuses every request the policy does not allow."""

    def __init__(self, inner: httpx.AsyncBaseTransport, policy: HostPolicy | None = None) -> None:
        self._inner = inner
        self._policy = policy or HostPolicy()
        self.refused: list[str] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        try:
            self._policy.check(str(request.url))
        except DisallowedHostError:
            self.refused.append(str(request.url))
            raise
        return await self._inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self._inner.aclose()


def make_async_client(
    transport: httpx.AsyncBaseTransport | None = None,
    policy: HostPolicy | None = None,
    timeout_s: float = 30.0,
) -> httpx.AsyncClient:
    """The only way components should build an httpx client."""
    inner = transport or httpx.AsyncHTTPTransport(retries=0)
    return httpx.AsyncClient(
        transport=AllowListTransport(inner, policy),
        timeout=timeout_s,
        follow_redirects=False,  # a redirect could leave the allow-list
    )
