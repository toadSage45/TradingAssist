from __future__ import annotations

from datetime import datetime
from pathlib import Path

import asyncpg
import pytest
from redis.asyncio import Redis

from tradeassist.core.clock import IST, SimClock
from tradeassist.core.halt import HaltLatch, HaltReason, HaltStore
from tradeassist.infrastructure.halt_stores import (
    FileHaltStore,
    PostgresHaltStore,
    ValkeyHaltStore,
)

pytestmark = pytest.mark.integration

CLOCK = SimClock(datetime(2026, 12, 7, 10, 0, tzinfo=IST))


async def test_tri_layer_latch_roundtrip(migrated_db: str, valkey: Redis, tmp_path: Path) -> None:
    pool = await asyncpg.create_pool(migrated_db, min_size=1, max_size=2)
    assert pool is not None
    try:
        await pool.execute("DELETE FROM public.system_state")
        stores: list[HaltStore] = [
            PostgresHaltStore(pool),
            ValkeyHaltStore(valkey),
            FileHaltStore(tmp_path / "h"),
        ]
        latch = HaltLatch(CLOCK, stores)
        assert await latch.is_trading_allowed()
        assert await latch.halt(HaltReason.CLOCK_SKEW, "offset 180 ms") == 3

        fresh = HaltLatch(CLOCK, stores)  # simulated restart
        check = await fresh.check()
        assert check.reasons == ("postgres:CLOCK_SKEW", "valkey:CLOCK_SKEW", "file:CLOCK_SKEW")

        await fresh.resume("clock fixed, chrony resynced", reconciled=True, actor="operator")
        assert await fresh.is_trading_allowed()
    finally:
        await pool.close()


async def test_valkey_down_blocks_trading(tmp_path: Path) -> None:
    dead = Redis.from_url("redis://127.0.0.1:1/0", protocol=3, socket_connect_timeout=0.2)
    latch = HaltLatch(CLOCK, [ValkeyHaltStore(dead), FileHaltStore(tmp_path / "h")])
    check = await latch.check()
    assert check.halted
    assert check.reasons[0].startswith("valkey:unreadable")
    await dead.aclose()
