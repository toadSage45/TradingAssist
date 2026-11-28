from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from datetime import datetime

import httpx
import pytest

from tradeassist.core.clock import IST, SimClock
from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient
from tradeassist.infrastructure.http.hosts import (
    DisallowedHostError,
    HostPolicy,
    make_async_client,
)
from tradeassist.infrastructure.http.resilience import BreakerState, CircuitBreaker

START = datetime(2026, 12, 7, 8, 0, tzinfo=IST)
RSS = "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.nseindia.com/api/corporate-announcements?index=equities",
        "https://nseindia.com/api/event-calendar",
        "https://api.bseindia.com/BseIndiaAPI/api/AnnGetData/w",
        "https://www.bseindia.com/stock-share-price/reliance/500325/",
        "http://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml",
        "https://example.com/",
        "ftp://nsearchives.nseindia.com/content/x",
    ],
)
def test_policy_refuses(url: str) -> None:
    with pytest.raises(DisallowedHostError):
        HostPolicy().check(url)


@pytest.mark.parametrize(
    "url",
    [
        RSS,
        "https://nsearchives.nseindia.com/corporate/KHFM_28112026153415_NSE_OUTCOME_OF_BM_sd.pdf",
        "https://nsearchives.nseindia.com/content/fo/fo_secban.csv",
        "https://www.bseindia.com/data/xml/announcements.xml",
        "https://www.bseindia.com/Data/XML/CorpActionFeed.aspx",
        "https://www.bseindia.com/xml-data/corpfiling/AttachLive/e48eaa24.pdf",
        "https://beta.bseindia.com/Data/XML/BoardMeetingsFeed.xml",
        "https://api.upstox.com/v2/market/fii?data_type=NSE_EQ%7CCASH",
        "http://127.0.0.1:11434/api/chat",
    ],
)
def test_policy_allows(url: str) -> None:
    HostPolicy().check(url)


async def test_transport_refuses_before_sending() -> None:
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return httpx.Response(200)

    async with make_async_client(httpx.MockTransport(handler)) as client:
        with pytest.raises(DisallowedHostError):
            await client.get("https://www.nseindia.com/api/quote-equity?symbol=INFY")
        assert (await client.get(RSS)).status_code == 200
    assert sent == [RSS]


def _client(
    clock: SimClock, handler: Callable[[httpx.Request], httpx.Response]
) -> PoliteHttpClient:
    return PoliteHttpClient(
        clock, make_async_client(httpx.MockTransport(handler)), rng=random.Random(7)
    )


async def _run[T](clock: SimClock, aw: Awaitable[T], seconds: float = 300) -> T:
    task = asyncio.ensure_future(aw)
    await clock.advance(seconds)
    return await task


async def test_retries_5xx_then_succeeds() -> None:
    clock = SimClock(START)
    responses = iter([httpx.Response(503), httpx.Response(502), httpx.Response(200, content=b"ok")])
    client = _client(clock, lambda _r: next(responses))
    result = await _run(clock, client.get(RSS))
    assert result.ok
    assert result.content == b"ok"
    assert result.attempts == 3


async def test_retry_after_is_honoured() -> None:
    clock = SimClock(START)
    stamps: list[int] = []
    responses = iter([httpx.Response(429, headers={"Retry-After": "20"}), httpx.Response(200)])

    def handler(_r: httpx.Request) -> httpx.Response:
        stamps.append(clock.monotonic_ns())
        return next(responses)

    await _run(clock, _client(clock, handler).get(RSS))
    assert stamps[1] - stamps[0] >= 20 * 10**9


async def test_client_error_is_not_retried() -> None:
    clock = SimClock(START)
    calls: list[int] = []

    def handler(_r: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(404)

    result = await _run(clock, _client(clock, handler).get(RSS))
    assert result.status == 404
    assert len(calls) == 1


async def test_gives_up_and_breaker_opens() -> None:
    clock = SimClock(START)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    client = _client(clock, handler)
    with pytest.raises(FetchError, match="gave up after 4 attempts"):
        await _run(clock, client.get(RSS), seconds=20)
    with pytest.raises(FetchError, match="circuit open"):
        await _run(clock, client.get(RSS), seconds=20)  # 4 + 1 failures = threshold 5
    assert client.breaker("nsearchives.nseindia.com").state is BreakerState.OPEN


async def test_per_host_pacing_and_conditional_get() -> None:
    clock = SimClock(START)
    seen: list[tuple[int, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((clock.monotonic_ns(), request.headers.get("If-None-Match")))
        return httpx.Response(304)

    client = _client(clock, handler)
    first = client.get(RSS, etag='"abc"')
    second = client.get(RSS)
    results = await _run(clock, asyncio.gather(first, second))
    assert all(r.not_modified for r in results)
    assert seen[0][1] == '"abc"'
    assert seen[1][0] - seen[0][0] >= 10**9  # 1 request/s to nsearchives


async def test_breaker_half_open_trial() -> None:
    clock = SimClock(START)
    breaker = CircuitBreaker(clock, failure_threshold=2, reset_after_s=60)
    breaker.record_failure()
    breaker.record_failure()
    opened = breaker.state
    await clock.advance(61)
    cooled = breaker.state
    assert (opened, cooled) == (BreakerState.OPEN, BreakerState.HALF_OPEN)
    breaker.before_call()
    with pytest.raises(RuntimeError):
        breaker.before_call()  # only one trial at a time
    breaker.record_failure()
    reopened = breaker.state
    await clock.advance(61)
    breaker.before_call()
    breaker.record_success()
    assert (reopened, breaker.state) == (BreakerState.OPEN, BreakerState.CLOSED)


def test_every_configured_source_is_compliant() -> None:
    """Compliance test (Phase 1.7): every URL the code knows about passes the allow-list."""
    from tradeassist.infrastructure.feeds.nse_files import FO_SECBAN_CURRENT
    from tradeassist.infrastructure.feeds.rss import FEED_URLS
    from tradeassist.infrastructure.instruments.refresh import DEFAULT_SOURCES

    policy = HostPolicy()
    for url in [*FEED_URLS.values(), *DEFAULT_SOURCES.values(), FO_SECBAN_CURRENT]:
        policy.check(url)
