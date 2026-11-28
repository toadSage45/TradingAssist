from __future__ import annotations

from datetime import date, datetime

import asyncpg
import pytest

from tradeassist.core.clock import IST
from tradeassist.domain.screener.funnel import Candidate, StageResult
from tradeassist.infrastructure.screener_runs import store_stage

pytestmark = pytest.mark.integration


async def test_store_stage_results(migrated_db: str) -> None:
    pool = await asyncpg.create_pool(migrated_db, min_size=1, max_size=2)
    assert pool is not None
    try:
        result = StageResult(
            "A", [Candidate("AAA", 1, 72.5, {"gap": 20.0}, {"gap": 1.4})], {"BBB": ("FO_BAN",)}
        )
        at = datetime(2026, 11, 30, 9, 12, 30, tzinfo=IST)
        await store_stage(pool, date(2026, 11, 30), result, at)
        await store_stage(pool, date(2026, 11, 30), result, at)  # idempotent
        row = await pool.fetchrow(
            "SELECT candidates->0->>'symbol' AS s, rejected->'BBB'->>0 AS r"
            " FROM public.screener_runs"
        )
        assert row is not None
        assert (row["s"], row["r"]) == ("AAA", "FO_BAN")
    finally:
        await pool.close()
