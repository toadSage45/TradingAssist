from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from tradeassist.core.clock import IST, SimClock
from tradeassist.core.halt import HaltLatch, HaltReason, HaltState, ResumeRefusedError
from tradeassist.infrastructure.halt_stores import FileHaltStore

CLOCK = SimClock(datetime(2026, 12, 7, 10, 0, tzinfo=IST))


class MemoryStore:
    def __init__(self, name: str, fail_read: bool = False, fail_write: bool = False) -> None:
        self.name = name
        self.state: HaltState | None = None
        self.fail_read = fail_read
        self.fail_write = fail_write

    async def read(self) -> HaltState | None:
        if self.fail_read:
            raise ConnectionError("down")
        return self.state

    async def write(self, state: HaltState) -> None:
        if self.fail_write:
            raise ConnectionError("down")
        self.state = state


async def test_fresh_latch_allows_trading(tmp_path: Path) -> None:
    latch = HaltLatch(CLOCK, [FileHaltStore(tmp_path / "halt"), MemoryStore("valkey")])
    assert await latch.is_trading_allowed()


async def test_unreadable_store_fails_closed() -> None:
    latch = HaltLatch(CLOCK, [MemoryStore("pg"), MemoryStore("valkey", fail_read=True)])
    check = await latch.check()
    assert check.halted
    assert check.reasons == ("valkey:unreadable:ConnectionError",)


async def test_halt_persists_across_restart(tmp_path: Path) -> None:
    path = tmp_path / "TRADING_HALTED"
    latch = HaltLatch(CLOCK, [FileHaltStore(path)])
    assert await latch.halt(HaltReason.KILL_SWITCH, "manual test") == 1
    restarted = HaltLatch(CLOCK, [FileHaltStore(path)])  # new process, empty memory
    check = await restarted.check()
    assert check.halted
    assert check.reasons == ("file:KILL_SWITCH",)


async def test_halt_survives_store_write_failures() -> None:
    latch = HaltLatch(CLOCK, [MemoryStore("pg", fail_write=True), MemoryStore("valkey")])
    assert await latch.halt(HaltReason.STALE_DATA) == 1
    assert latch.halted_in_memory
    assert not await latch.is_trading_allowed()


async def test_resume_requires_ack_and_reconciliation(tmp_path: Path) -> None:
    store = FileHaltStore(tmp_path / "halt")
    latch = HaltLatch(CLOCK, [store])
    await latch.halt(HaltReason.MANUAL)
    with pytest.raises(ResumeRefusedError, match="acknowledgement"):
        await latch.resume(" ", reconciled=True, actor="op")
    with pytest.raises(ResumeRefusedError, match="reconciled"):
        await latch.resume("checked", reconciled=False, actor="op")
    await latch.resume("positions flat, verified", reconciled=True, actor="op")
    assert await latch.is_trading_allowed()


async def test_resume_fails_if_any_store_cannot_be_cleared() -> None:
    bad = MemoryStore("valkey")
    latch = HaltLatch(CLOCK, [MemoryStore("pg"), bad])
    await latch.halt(HaltReason.MANUAL)
    bad.fail_write = True
    with pytest.raises(ResumeRefusedError, match="could not clear"):
        await latch.resume("ok", reconciled=True, actor="op")
    assert latch.halted_in_memory
