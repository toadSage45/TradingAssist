"""Nightly screener job (Phase 2.1/2.4), research node, ~17:30 IST on trading days.

1. sector map from NSE constituent files; 2. today's bhavcopy; 3. per F&O stock: today's
1-minute bars + ~200 days of daily bars (Upstox V3, adjusted); 4. data-quality checks vs
bhavcopy; 5. merge into the Parquet lake (+ a quality report); 6. opening-minute volume
history from the lake; 7. state for the **next** trading day -> file + Valkey.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path

import orjson
import polars as pl
import structlog
from redis.asyncio import Redis

from tradeassist.config.calendar import NseCalendar
from tradeassist.core.clock import IST, Clock
from tradeassist.domain.instruments import Instrument
from tradeassist.domain.screener.funnel import SymbolState
from tradeassist.infrastructure.feeds.nse_files import (
    BhavRow,
    bhavcopy_udiff_url,
    index_constituents_url,
    parse_bhavcopy_udiff,
    parse_index_constituents,
)
from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient
from tradeassist.infrastructure.screener_state import encode_states, publish_state, write_state_file
from tradeassist.research.market_data.history import HistoryError, UpstoxHistoryClient
from tradeassist.research.market_data.lake import MinuteLake, SymbolBars
from tradeassist.research.market_data.quality import check_day
from tradeassist.research.market_data.sectors import MARKET, NIFTY50_KEY, SECTORS, build_sector_map
from tradeassist.research.pipeline_calendar import is_expiry_or_rollover
from tradeassist.research.screener_state import DailyBar, build_state

log = structlog.get_logger(__name__)
DAILY_LOOKBACK = timedelta(days=200)
OPENING_MINUTES = 5


@dataclass(slots=True)
class NightlyReport:
    trade_date: date
    next_day: date
    symbols: int = 0
    lake_rows: int = 0
    unusable: dict[str, list[str]] = field(default_factory=dict)
    fetch_errors: dict[str, str] = field(default_factory=dict)
    states: int = 0


def session_open(calendar: NseCalendar, day: date) -> datetime:
    """Minute 0 for RVOL buckets: the calendar's open (special sessions differ)."""
    specials = calendar.special_sessions(day)
    opening = specials[0].market_open if specials else time(9, 15)
    return datetime.combine(day, opening, tzinfo=IST)


def opening_volumes(
    frame: pl.DataFrame, calendar: NseCalendar
) -> dict[str, dict[date, dict[int, int]]]:
    """symbol -> day -> {minute offset: volume} for the first OPENING_MINUTES minutes."""
    out: dict[str, dict[date, dict[int, int]]] = {}
    if frame.is_empty():
        return out
    for row in frame.select("symbol", "ts", "volume").iter_rows():
        symbol, ts, volume = row[0], row[1].astimezone(IST), int(row[2])
        offset = int((ts - session_open(calendar, ts.date())).total_seconds() // 60)
        if 0 <= offset < OPENING_MINUTES:
            out.setdefault(symbol, {}).setdefault(ts.date(), {})[offset] = volume
    return out


def session_minutes(calendar: NseCalendar, day: date) -> int:
    """Expected 1-minute bars: 375 for a regular session, the special session's length else."""
    specials = calendar.special_sessions(day)
    if not specials:
        return 375
    return sum(
        int(
            (datetime.combine(day, s.close) - datetime.combine(day, s.market_open)).total_seconds()
            // 60
        )
        for s in specials
    )


def excluded_days(calendar: NseCalendar, days: Sequence[date]) -> frozenset[date]:
    """Expiry/rollover days and special sessions never enter an RVOL baseline."""
    return frozenset(
        d for d in days if is_expiry_or_rollover(calendar, d) or calendar.special_sessions(d)
    )


class NightlyScreenerJob:
    def __init__(
        self,
        clock: Clock,
        calendar: NseCalendar,
        http: PoliteHttpClient,
        history: UpstoxHistoryClient,
        lake: MinuteLake,
        state_dir: Path,
        valkey: Redis | None,
    ) -> None:
        self._clock = clock
        self._calendar = calendar
        self._http = http
        self._history = history
        self._lake = lake
        self._state_dir = state_dir
        self._valkey = valkey

    async def _sector_map(self) -> dict[str, str]:
        constituents: dict[str, set[str]] = {}
        for sector in SECTORS:
            try:
                result = await self._http.get(index_constituents_url(sector.slug))
            except FetchError as exc:
                log.warning("sector_list_unavailable", sector=sector.name, error=exc.reason)
                continue
            if result.ok:
                parsed = parse_index_constituents(result.content.decode("utf-8", errors="replace"))
                constituents[sector.slug] = {isin for isin, _ in parsed.values()}
        return build_sector_map(constituents)

    async def _bhavcopy(self, day: date) -> dict[str, BhavRow]:
        try:
            result = await self._http.get(bhavcopy_udiff_url(day))
            return parse_bhavcopy_udiff(result.content) if result.ok else {}
        except (FetchError, ValueError) as exc:
            log.warning("bhavcopy_unavailable", day=day.isoformat(), error=repr(exc))
            return {}

    async def run(self, day: date, universe: Sequence[Instrument]) -> NightlyReport:
        next_day = self._calendar.next_trading_day(day)
        report = NightlyReport(day, next_day, symbols=len(universe))
        sectors = await self._sector_map()
        bhav = await self._bhavcopy(day)
        expected = session_minutes(self._calendar, day)
        batches: list[SymbolBars] = []
        daily: dict[str, list[DailyBar]] = {}
        for inst in universe:
            key = inst.broker_tokens.get("upstox", f"NSE_EQ|{inst.isin}")
            try:
                minute = await self._history.minute_bars(key, day, day)
                days = await self._history.daily_bars(key, day - DAILY_LOOKBACK, day)
            except HistoryError as exc:
                report.fetch_errors[inst.symbol] = str(exc)
                continue
            daily[inst.symbol] = [
                DailyBar(b.ts.date(), b.open, b.high, b.low, b.close, b.volume) for b in days
            ]
            prev = [b.close for b in days if b.ts.date() < day]
            quality = check_day(
                inst.symbol, minute, expected_minutes=expected,
                prev_close=prev[-1] if prev else None, bhav=bhav.get(inst.symbol),
            )  # fmt: skip
            if not quality.usable:
                report.unusable[inst.symbol] = [f"{i.value}:{d}" for i, d in quality.issues]
            batches.append(SymbolBars(inst.symbol, inst.isin, minute))
        report.lake_rows = self._lake.write_day(day, batches, self._clock.now_utc())
        quality_path = self._lake.root / "quality" / f"{day.isoformat()}.json"
        quality_path.parent.mkdir(parents=True, exist_ok=True)
        quality_path.write_bytes(
            orjson.dumps({"unusable": report.unusable, "fetch_errors": report.fetch_errors})
        )
        sessions = [self._calendar.previous_trading_day(next_day, n) for n in range(20, 0, -1)]
        frame = self._lake.read([i.symbol for i in universe], sessions[0], sessions[-1])
        volumes = opening_volumes(frame, self._calendar)
        skip = excluded_days(self._calendar, sessions)
        nifty = [
            (b.ts.date(), b.close / 100)
            for b in await self._history.daily_bars(NIFTY50_KEY, day - DAILY_LOOKBACK, day)
        ]
        states: list[SymbolState] = []
        for inst in universe:
            if inst.symbol not in daily or inst.symbol in report.unusable:
                continue
            state = build_state(
                inst.symbol, inst.isin, sectors.get(inst.isin, MARKET), daily[inst.symbol], nifty,
                volumes.get(inst.symbol, {}), next_day, skip,
            )  # fmt: skip
            if state is not None:
                states.append(state)
        raw = encode_states(next_day, self._clock.now_utc().isoformat(), states)
        write_state_file(self._state_dir, next_day, raw)
        if self._valkey is not None:
            await publish_state(self._valkey, next_day, raw)
        report.states = len(states)
        log.info("nightly_screener_done", day=day.isoformat(), states=len(states),
                 unusable=len(report.unusable), errors=len(report.fetch_errors))  # fmt: skip
        return report
