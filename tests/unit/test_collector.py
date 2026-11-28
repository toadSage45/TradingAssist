from __future__ import annotations

import asyncio
import random
from datetime import datetime, timedelta

import httpx

from tests.unit.test_feeds import DIRECTORY, FILES, GOLDEN
from tradeassist.apps.collector.service import (
    MARKET_POLL,
    OFF_HOURS_POLL,
    Collector,
    poll_interval,
)
from tradeassist.core.clock import IST, SimClock
from tradeassist.infrastructure.feeds.ledger import MemoryLedger
from tradeassist.infrastructure.feeds.rss import FEED_URLS, FeedSource
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client

START = datetime(2026, 12, 7, 8, 0, tzinfo=IST)
BY_URL = {FEED_URLS[s]: (GOLDEN / f).read_bytes() for s, f in FILES.items()}


def _collector(clock: SimClock, handler: httpx.MockTransport) -> tuple[Collector, MemoryLedger]:
    ledger = MemoryLedger()
    http = PoliteHttpClient(clock, make_async_client(handler), rng=random.Random(1))
    return Collector(clock, http, ledger, lambda: DIRECTORY), ledger


async def _cycle(clock: SimClock, collector: Collector):  # type: ignore[no-untyped-def]
    task = asyncio.ensure_future(collector.run_cycle())
    await clock.advance(120)
    return await task


async def test_cycle_ingests_dedups_and_records_polls() -> None:
    clock = SimClock(START)
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(200, content=BY_URL[str(request.url)], headers={"ETag": '"v1"'})

    collector, ledger = _collector(clock, httpx.MockTransport(handler))
    first = await _cycle(clock, collector)
    assert first.all_ok
    total = sum(r.items_total for r in first.results)
    assert first.new_items == total == len(ledger.entries)
    resolved = {e.symbol for e in ledger.entries.values() if e.symbol}
    assert {"KHFM", "TECHM", "TRANSRAILL"} <= resolved
    second = await _cycle(clock, collector)
    assert second.new_items == 0  # same feed content -> nothing new
    assert len(ledger.polls) == 2 * len(FeedSource)
    assert all(r.record.ok for r in ledger.polls)
    nse_ann = [p for p in ledger.polls if p.record.source == "NSE_ANN"]
    assert nse_ann[0].record.oldest_item_at == datetime(2026, 11, 28, 0, 28, 26, tzinfo=IST)
    assert all("nseindia.com/api" not in u and "api.bseindia.com" not in u for u in requested)


async def test_conditional_get_and_failures_are_recorded() -> None:
    clock = SimClock(START)

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "bseindia" in url:
            return httpx.Response(503)
        if request.headers.get("If-None-Match") == '"v1"':
            return httpx.Response(304)
        return httpx.Response(200, content=BY_URL[url], headers={"ETag": '"v1"'})

    collector, ledger = _collector(clock, httpx.MockTransport(handler))
    await _cycle(clock, collector)
    report = await _cycle(clock, collector)
    by_source = {r.record.source: r for r in report.results}
    assert by_source["NSE_ANN"].http_status == 304
    assert by_source["NSE_ANN"].record.ok
    assert not by_source["BSE_ANN"].record.ok
    assert "BSE" not in {e.item.source.exchange for e in ledger.entries.values()}


async def test_html_error_page_is_a_failed_poll() -> None:
    clock = SimClock(START)
    collector, ledger = _collector(
        clock, httpx.MockTransport(lambda _r: httpx.Response(200, content=b"<html>blocked</html>"))
    )
    report = await _cycle(clock, collector)
    assert not report.all_ok
    assert all(r.error and "not an RSS" in r.error for r in report.results)
    assert ledger.entries == {}


def test_poll_interval() -> None:
    assert poll_interval(datetime(2026, 12, 7, 10, 0, tzinfo=IST), True) == MARKET_POLL
    assert poll_interval(datetime(2026, 12, 7, 16, 0, tzinfo=IST), True) == OFF_HOURS_POLL
    assert poll_interval(datetime(2026, 12, 6, 10, 0, tzinfo=IST), False) == OFF_HOURS_POLL
    assert timedelta(seconds=90) >= MARKET_POLL
