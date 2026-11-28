"""Persist Stage A/B results with per-symbol reasons (migration 0005)."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime

import asyncpg
import orjson

from tradeassist.domain.screener.funnel import StageResult


async def store_stage(pool: asyncpg.Pool, day: date, result: StageResult, at: datetime) -> None:
    await pool.execute(
        "INSERT INTO public.screener_runs (trade_date, stage, run_at, candidates, rejected)"
        " VALUES ($1, $2, $3, $4::jsonb, $5::jsonb) ON CONFLICT (trade_date, stage) DO UPDATE"
        " SET run_at = EXCLUDED.run_at, candidates = EXCLUDED.candidates,"
        " rejected = EXCLUDED.rejected",
        day,
        result.stage,
        at,
        orjson.dumps([asdict(c) for c in result.candidates]).decode(),
        orjson.dumps(result.rejected).decode(),
    )
