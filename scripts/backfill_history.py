"""One-time backfill of 1-minute history into the Parquet lake (Phase 2.1). You run this.

    just with-secrets uv run python scripts/backfill_history.py --years 3 --symbols-file fo.txt

~200 symbols x 36 months ≈ 7,200 Upstox requests (about 2-3 h at the polite rate). Safe to
stop and re-run: days already in the lake are merged idempotently. ``--symbols-file`` holds
lines ``SYMBOL,ISIN`` (default: today's F&O list from the instrument master in Postgres).
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import asyncpg

from tradeassist.config.settings import load_settings
from tradeassist.core.clock import RealClock
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client
from tradeassist.infrastructure.instruments.repository import load_master
from tradeassist.research.market_data.history import (
    HistBar,
    HistoryError,
    UpstoxHistoryClient,
    month_chunks,
)
from tradeassist.research.market_data.lake import MinuteLake, SymbolBars


def _read_symbols(path: Path) -> list[tuple[str, str]]:
    rows = [line.strip().split(",") for line in path.read_text().splitlines() if line.strip()]
    return [(r[0], r[1]) for r in rows]


async def _universe(args: argparse.Namespace) -> list[tuple[str, str]]:
    if args.symbols_file:
        return _read_symbols(Path(args.symbols_file))
    settings = load_settings(None)
    if settings.postgres_dsn is None:
        raise SystemExit("pass --symbols-file or set postgres_dsn in secrets")
    pool = await asyncpg.create_pool(settings.postgres_dsn.get_secret_value(), max_size=1)
    try:
        master = await load_master(pool)
    finally:
        await pool.close()
    if master is None:
        raise SystemExit("no instrument master in Postgres")
    return sorted(
        (i.symbol, i.isin)
        for i in master.instruments.values()
        if i.is_fo_underlying and i.series == "EQ"
    )


async def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", type=int, default=3)
    parser.add_argument("--symbols-file")
    parser.add_argument("--lake", default="data/lake")
    args = parser.parse_args(argv)
    settings = load_settings(None)
    if settings.upstox_analytics_token is None:
        raise SystemExit("upstox_analytics_token missing (run through `just with-secrets`)")
    clock = RealClock()
    history = UpstoxHistoryClient(
        PoliteHttpClient(
            clock, make_async_client(timeout_s=60), intervals_s={"api.upstox.com": 0.13}
        ),
        settings.upstox_analytics_token.get_secret_value(),
    )
    lake = MinuteLake(Path(args.lake))
    end = clock.today_ist() - timedelta(days=1)
    start = date(end.year - args.years, end.month, 1)
    universe = await _universe(args)
    months = list(month_chunks(start, end))
    print(
        f"{len(universe)} symbols x {len(months)} months = {len(universe) * len(months)} requests"
    )
    for lo, hi in months:
        by_day: dict[date, list[SymbolBars]] = defaultdict(list)
        for symbol, isin in universe:
            try:
                bars: list[HistBar] = await history.candles(f"NSE_EQ|{isin}", "minutes", 1, lo, hi)
            except HistoryError as exc:
                print(f"  {symbol} {lo:%Y-%m}: {exc}")
                continue
            per_day: dict[date, list[HistBar]] = defaultdict(list)
            for bar in bars:
                per_day[bar.ts.date()].append(bar)
            for day, day_bars in per_day.items():
                by_day[day].append(SymbolBars(symbol, isin, day_bars))
        for day in sorted(by_day):
            lake.write_day(day, by_day[day], clock.now_utc())
        print(f"{lo:%Y-%m}: {len(by_day)} trading days written")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
