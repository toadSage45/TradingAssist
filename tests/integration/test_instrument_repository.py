from __future__ import annotations

from datetime import date

import asyncpg
import pytest

from tradeassist.domain.instruments import Instrument, MasterSnapshot, diff_masters
from tradeassist.domain.money import Paise
from tradeassist.infrastructure.instruments.repository import (
    apply_master,
    load_master,
    record_rejection,
)

pytestmark = pytest.mark.integration


def _inst(isin: str, symbol: str) -> Instrument:
    return Instrument(
        isin,
        symbol,
        symbol,
        "EQ",
        Paise(10),
        True,
        True,
        True,
        fo_lot_size=500,
        broker_tokens={"upstox": f"NSE_EQ|{isin}"},
    )


async def test_apply_load_and_rename(migrated_db: str) -> None:
    pool = await asyncpg.create_pool(migrated_db, min_size=1, max_size=2)
    assert pool is not None
    try:
        day1, day2 = date(2026, 11, 27), date(2026, 11, 30)
        first = MasterSnapshot(day1, {"INE758T01015": _inst("INE758T01015", "ZOMATO")})
        await apply_master(pool, first, None)
        loaded = await load_master(pool)
        assert loaded == first

        second = MasterSnapshot(day2, {"INE758T01015": _inst("INE758T01015", "ETERNAL")})
        await apply_master(pool, second, diff_masters(first, second))
        loaded = await load_master(pool)
        assert loaded is not None
        assert loaded.trading_date == day2
        history = await pool.fetch(
            "SELECT symbol, valid_from, valid_to FROM public.instrument_symbol_history"
            " ORDER BY valid_from"
        )
        assert [tuple(r) for r in history] == [("ZOMATO", day1, day2), ("ETERNAL", day2, None)]

        await record_rejection(pool, date(2026, 12, 1), "only 12 EQ instruments")
        runs = await pool.fetch(
            "SELECT trading_date, status FROM public.instrument_master_runs ORDER BY 1"
        )
        assert [r["status"] for r in runs] == ["APPLIED", "APPLIED", "REJECTED"]
    finally:
        await pool.close()
