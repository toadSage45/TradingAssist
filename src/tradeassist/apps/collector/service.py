"""Always-on RSS collector (Phase 1.2). Runs on the OCI execution node, 24x7.

Each cycle polls every official feed once (paced per host by ``PoliteHttpClient``),
resolves items to instruments, writes new ones to ``rss_ledger`` and records the poll in
``collector_polls`` (success or failure) so gaps are measurable. No PDFs, no ML.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

import structlog

from tradeassist.core.clock import IST, Clock
from tradeassist.domain.feed_health import PollRecord
from tradeassist.domain.issuers import IssuerDirectory
from tradeassist.infrastructure.feeds.ledger import LedgerEntry, LedgerStore, PollResult
from tradeassist.infrastructure.feeds.rss import FEED_URLS, FeedParseError, FeedSource, parse_feed
from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient

log = structlog.get_logger(__name__)

MARKET_POLL = timedelta(seconds=75)  # 60-90 s during 09:00-15:30 on trading days
OFF_HOURS_POLL = timedelta(minutes=7)  # 5-10 min otherwise
_MARKET_START, _MARKET_END = time(9, 0), time(15, 30)


def poll_interval(now: datetime, is_trading_day: bool) -> timedelta:
    local = now.astimezone(IST)
    if is_trading_day and _MARKET_START <= local.time() < _MARKET_END:
        return MARKET_POLL
    return OFF_HOURS_POLL


@dataclass(slots=True)
class _Conditional:
    etag: str | None = None
    last_modified: str | None = None


@dataclass(slots=True)
class CycleReport:
    results: list[PollResult] = field(default_factory=list)
    new_entries: list[LedgerEntry] = field(default_factory=list)

    @property
    def all_ok(self) -> bool:
        return all(r.record.ok for r in self.results)

    @property
    def new_items(self) -> int:
        return sum(r.items_new for r in self.results)


class Collector:
    def __init__(
        self,
        clock: Clock,
        http: PoliteHttpClient,
        ledger: LedgerStore,
        directory: Callable[[], IssuerDirectory],
        sources: Sequence[FeedSource] = tuple(FeedSource),
        on_cycle: Callable[[CycleReport], Awaitable[None]] | None = None,
    ) -> None:
        self._clock = clock
        self._http = http
        self._ledger = ledger
        self._directory = directory
        self._sources = tuple(sources)
        self._conditional = {s: _Conditional() for s in self._sources}
        self._on_cycle = on_cycle

    async def poll(self, source: FeedSource) -> PollResult:
        result, _ = await self._poll(source)
        return result

    async def _poll(self, source: FeedSource) -> tuple[PollResult, list[LedgerEntry]]:
        started = self._clock.now_utc()
        cond = self._conditional[source]
        status: int | None = None
        try:
            fetched = await self._http.get(
                FEED_URLS[source], etag=cond.etag, last_modified=cond.last_modified
            )
            status = fetched.status
            if fetched.not_modified:
                result = PollResult(
                    PollRecord(source.value, started, self._clock.now_utc(), True), status, 0, 0
                )
                await self._ledger.record_poll(result)
                return result, []
            if not fetched.ok:
                raise FetchError(FEED_URLS[source], f"HTTP {status}")
            items = parse_feed(source, fetched.content)
        except (FetchError, FeedParseError) as exc:
            result = PollResult(
                PollRecord(source.value, started, self._clock.now_utc(), False),
                status,
                0,
                0,
                str(exc),
            )
            log.warning("collector_poll_failed", source=source.value, error=str(exc))
            await self._ledger.record_poll(result)
            return result, []
        cond.etag, cond.last_modified = fetched.etag, fetched.last_modified
        directory = self._directory()
        seen_at = self._clock.now_utc()
        entries = []
        for item in items:
            inst = directory.resolve(source.exchange, item.company, item.link, item.bse_code)
            entries.append(
                LedgerEntry(
                    item, inst.isin if inst else None, inst.symbol if inst else None, seen_at
                )
            )
        new_keys = set(await self._ledger.insert(entries))
        new = len(new_keys)
        stamps = [i.published_at for i in items if i.published_at is not None]
        result = PollResult(
            PollRecord(
                source.value, started, self._clock.now_utc(), True, min(stamps) if stamps else None
            ),
            status,
            len(items),
            new,
        )
        await self._ledger.record_poll(result)
        return result, [e for e in entries if e.item.dedup_key in new_keys]

    async def run_cycle(self) -> CycleReport:
        report = CycleReport()
        for source in self._sources:
            result, fresh = await self._poll(source)
            report.results.append(result)
            report.new_entries.extend(fresh)
        log.info("collector_cycle", ok=report.all_ok, new_items=report.new_items)
        if self._on_cycle is not None:
            await self._on_cycle(report)
        return report

    async def run_forever(self, is_trading_day: Callable[[datetime], bool]) -> None:
        while True:
            cycle_start = self._clock.monotonic_ns()
            await self.run_cycle()
            now = self._clock.now_utc()
            interval = poll_interval(now, is_trading_day(now))
            elapsed_s = (self._clock.monotonic_ns() - cycle_start) / 1e9
            await self._clock.sleep(max(1.0, interval.total_seconds() - elapsed_s))
