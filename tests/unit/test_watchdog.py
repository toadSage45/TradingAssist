from __future__ import annotations

from datetime import datetime

from tests.unit.test_halt import MemoryStore
from tradeassist.core.clock import IST, SimClock
from tradeassist.core.halt import HaltLatch
from tradeassist.core.watchdog import Verdict, Watchdog, parse_chrony_tracking

START = datetime(2026, 12, 7, 10, 0, tzinfo=IST)


def _make() -> tuple[SimClock, HaltLatch, Watchdog, list[str]]:
    clock = SimClock(START)
    latch = HaltLatch(clock, [MemoryStore("mem")])
    calls: list[str] = []

    async def reconnect() -> None:
        calls.append("reconnect")

    async def block() -> None:
        calls.append("block")

    return (
        clock,
        latch,
        Watchdog(clock, latch, on_reconnect=reconnect, on_block_entries=block),
        calls,
    )


async def test_lag_thresholds() -> None:
    _, latch, dog, _ = _make()
    assert await dog.observe_lag(0.1) is Verdict.OK
    assert await dog.observe_lag(0.3) is Verdict.WARN
    assert await latch.is_trading_allowed()
    assert await dog.observe_lag(1.5) is Verdict.HALT
    assert not await latch.is_trading_allowed()


async def test_tick_silence_reconnects_then_blocks_once() -> None:
    clock, latch, dog, calls = _make()
    assert await dog.observe_tick_silence(True) is Verdict.OK  # no tick yet (pre-open)
    dog.on_tick()
    await clock.advance(10)
    assert await dog.observe_tick_silence(True) is Verdict.OK
    await clock.advance(6)
    assert await dog.observe_tick_silence(True) is Verdict.RECONNECT
    assert await dog.observe_tick_silence(True) is Verdict.RECONNECT
    await clock.advance(50)
    assert await dog.observe_tick_silence(True) is Verdict.BLOCK_ENTRIES
    assert await dog.observe_tick_silence(True) is Verdict.BLOCK_ENTRIES
    assert calls == ["reconnect", "block"]
    assert dog.entries_blocked
    assert await latch.is_trading_allowed()  # silence blocks entries; it is not a halt
    assert await dog.observe_tick_silence(False) is Verdict.OK  # outside the session


async def test_error_burst_window() -> None:
    clock, _, dog, calls = _make()
    for _ in range(19):
        assert await dog.observe_error() is Verdict.OK
        await clock.advance(4)  # 19 errors over 76 s: the window keeps < 20
    for _ in range(20):
        result = await dog.observe_error()
    assert result is Verdict.BLOCK_ENTRIES
    assert calls == ["block"]


async def test_skew_fails_closed() -> None:
    _, _latch, dog, _ = _make()
    assert await dog.observe_skew(0.002) is Verdict.OK
    assert await dog.observe_skew(-0.150) is Verdict.HALT
    _, latch2, dog2, _ = _make()
    assert await dog2.observe_skew(None) is Verdict.HALT
    assert not await latch2.is_trading_allowed()


async def test_lag_probe_under_simclock_reports_zero_lag() -> None:
    import asyncio

    clock, _, dog, _ = _make()
    task = asyncio.create_task(dog.run_lag_probe(0.5))
    await clock.advance(2)
    task.cancel()
    from tradeassist.core import metrics

    assert metrics.EVENT_LOOP_LAG._value.get() == 0.0


def test_parse_chrony() -> None:
    sample = (
        "Reference ID    : A9FEA97B (169.254.169.123)\n"
        "Stratum         : 4\n"
        "System time     : 0.000123456 seconds slow of NTP time\n"
        "Last offset     : +0.000001 seconds\n"
    )
    assert parse_chrony_tracking(sample) == -0.000123456
    assert parse_chrony_tracking(sample.replace("slow", "fast")) == 0.000123456
    assert parse_chrony_tracking("garbage") is None
