from __future__ import annotations

from datetime import date
from pathlib import Path

import asyncpg
import pytest
from redis.asyncio import Redis

from tests.unit.test_scorecards import DAY, card, manifest
from tradeassist.domain.scorecard import OverallHealth
from tradeassist.infrastructure.scorecards import (
    TTL_S,
    card_key,
    publish,
    read_catalysts,
    store_copy,
    write_snapshot,
)

pytestmark = pytest.mark.integration


async def test_publish_read_and_staleness(valkey: Redis, tmp_path: Path) -> None:
    await publish(valkey, manifest(), [card("A"), card("B")])
    view = await read_catalysts(valkey, ["A", "B", "C"], DAY, tmp_path)
    assert view.trading_allowed
    assert view.source == "valkey"
    assert set(view.scorecards) == {"A", "B"}
    assert 0 < await valkey.ttl(card_key(DAY, "A")) <= TTL_S
    tomorrow = await read_catalysts(valkey, ["A"], date(2026, 12, 8), tmp_path)
    assert tomorrow.halt_reason == "CATALYST_MANIFEST_MISSING"
    await publish(valkey, manifest(OverallHealth.HALT), [card("A")])
    assert not (await read_catalysts(valkey, ["A"], DAY, tmp_path)).trading_allowed


async def test_valkey_down_uses_todays_snapshot(tmp_path: Path) -> None:
    dead = Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.2)
    write_snapshot(tmp_path, manifest(), [card("A")])
    view = await read_catalysts(dead, ["A"], DAY, tmp_path)
    assert view.trading_allowed
    assert view.source == "snapshot"
    assert not (await read_catalysts(dead, ["A"], date(2026, 12, 8), tmp_path)).trading_allowed
    await dead.aclose()


async def test_execution_postgres_copy(migrated_db: str) -> None:
    pool = await asyncpg.create_pool(migrated_db, min_size=1, max_size=2)
    assert pool is not None
    try:
        await store_copy(pool, manifest(), [card("A"), card("B")])
        await store_copy(pool, manifest(), [card("A")])  # idempotent re-run
        assert await pool.fetchval("SELECT count(*) FROM public.catalyst_scorecards") == 2
        health = await pool.fetchval("SELECT manifest->>'overall_health' FROM public.catalyst_runs")
        assert health == "GREEN"
    finally:
        await pool.close()
