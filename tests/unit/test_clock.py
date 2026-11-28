from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from tradeassist.core.clock import IST, Clock, RealClock, SimClock, ns_to_utc, utc_to_ns

START = datetime(2026, 12, 7, 9, 0, tzinfo=IST)


def test_ns_roundtrip_keeps_microseconds() -> None:
    dt = datetime(2026, 12, 7, 3, 30, 15, 123456, tzinfo=UTC)
    assert ns_to_utc(utc_to_ns(dt)) == dt


def test_utc_to_ns_rejects_naive() -> None:
    with pytest.raises(ValueError, match="naive"):
        utc_to_ns(datetime(2026, 1, 1))


def test_both_clocks_satisfy_protocol() -> None:
    assert isinstance(RealClock(), Clock)
    assert isinstance(SimClock(START), Clock)


def test_sim_clock_reports_ist() -> None:
    clock = SimClock(START)
    assert clock.now_ist() == START
    assert clock.today_ist() == START.date()


async def test_sleepers_wake_in_time_order_with_fifo_ties() -> None:
    clock = SimClock(START)
    order: list[str] = []

    async def sleeper(name: str, seconds: float) -> None:
        await clock.sleep(seconds)
        order.append(f"{name}@{clock.now_ist():%H:%M:%S}")

    tasks = [
        asyncio.create_task(sleeper("b", 60)),
        asyncio.create_task(sleeper("a", 30)),
        asyncio.create_task(sleeper("c", 60)),
    ]
    await clock.advance(120)
    await asyncio.gather(*tasks)
    assert order == ["a@09:00:30", "b@09:01:00", "c@09:01:00"]
    assert clock.now_ist() == START + timedelta(seconds=120)


async def test_drain_handles_multi_await_chains() -> None:
    """A coroutine that awaits several times before sleeping again must not be missed."""
    clock = SimClock(START)
    ticks: list[int] = []

    async def worker() -> None:
        for i in range(3):
            await clock.sleep(10)
            for _ in range(5):
                await asyncio.sleep(0)
            ticks.append(i)

    task = asyncio.create_task(worker())
    await clock.advance(30)
    await task
    assert ticks == [0, 1, 2]


async def test_cancelled_sleeper_is_skipped() -> None:
    clock = SimClock(START)
    task = asyncio.create_task(clock.sleep(10))
    await asyncio.sleep(0)
    task.cancel()
    await clock.advance(20)
    assert task.cancelled()
    assert clock.pending_sleepers == 0


async def test_cannot_move_backward() -> None:
    clock = SimClock(START)
    with pytest.raises(ValueError, match="backward"):
        await clock.advance_to(START - timedelta(seconds=1))


async def test_schedule_at_runs_at_due_time() -> None:
    clock = SimClock(START)
    seen: list[datetime] = []

    async def job() -> None:
        seen.append(clock.now_ist())

    due = START + timedelta(minutes=12, seconds=30)
    task = clock.schedule_at(due, job)
    await clock.advance_to(due + timedelta(minutes=1))
    await task
    assert seen == [due]


async def test_real_clock_basics() -> None:
    clock = RealClock()
    before = clock.monotonic_ns()
    await clock.sleep(0)
    assert clock.monotonic_ns() >= before
    assert clock.now_ist().tzinfo is IST
    assert clock.today_ist() == clock.now_ist().date()
    assert abs((clock.now_utc() - ns_to_utc(clock.timestamp_ns())).total_seconds()) < 1


async def test_naive_datetimes_rejected() -> None:
    clock = SimClock(START)
    naive = datetime(2026, 12, 7, 9, 0)

    async def job() -> None:
        return None

    with pytest.raises(ValueError, match="naive"):
        await clock.sleep_until(naive)
    with pytest.raises(ValueError, match="naive"):
        clock.schedule_at(naive, job)


async def test_sleep_until_past_returns_immediately() -> None:
    clock = SimClock(START)
    await clock.sleep_until(START - timedelta(minutes=1))
    await clock.sleep(0)
    assert clock.now_ist() == START
