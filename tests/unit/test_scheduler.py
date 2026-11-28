from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date, datetime, time

from tradeassist.config.calendar import NseCalendar
from tradeassist.core.clock import IST, SimClock
from tradeassist.core.scheduler import AsyncScheduler, Job, JobStatus

DAY = date(2026, 12, 7)  # Monday, CAS v2 regime


def _scheduler(clock: SimClock, calendar: NseCalendar) -> tuple[AsyncScheduler, list[str]]:
    log: list[str] = []

    def recorder(name: str) -> Callable[[], Awaitable[None]]:
        async def action() -> None:
            log.append(f"{name}@{clock.now_ist():%H:%M:%S}")

        return action

    sched = AsyncScheduler(clock=clock, is_trading_day=calendar.is_trading_day)
    sched.add(Job("stage_a", time(9, 12, 30), recorder("stage_a")))
    sched.add(Job("health", time(7, 45), recorder("health")))
    sched.add(Job("squareoff", time(15, 5), recorder("squareoff"), safety=True))
    return sched, log


async def test_runs_jobs_in_time_order(calendar: NseCalendar) -> None:
    clock = SimClock(datetime(2026, 12, 7, 7, 0, tzinfo=IST))
    sched, log = _scheduler(clock, calendar)
    run = asyncio.create_task(sched.run_day(DAY))
    await clock.advance_to(datetime(2026, 12, 7, 16, 0, tzinfo=IST))
    results = await run
    assert log == ["health@07:45:00", "stage_a@09:12:30", "squareoff@15:05:00"]
    assert [r.status for r in results] == [JobStatus.OK] * 3


async def test_misfire_skips_normal_jobs_but_runs_safety_jobs(calendar: NseCalendar) -> None:
    clock = SimClock(datetime(2026, 12, 7, 15, 30, tzinfo=IST))  # started late
    sched, log = _scheduler(clock, calendar)
    results = {r.name: r for r in await sched.run_day(DAY)}
    assert results["stage_a"].status is JobStatus.SKIPPED_MISFIRE
    assert results["health"].status is JobStatus.SKIPPED_MISFIRE
    assert results["squareoff"].status is JobStatus.OK
    assert log == ["squareoff@15:30:00"]


async def test_trading_jobs_skip_holidays(calendar: NseCalendar) -> None:
    holiday = date(2026, 12, 25)
    clock = SimClock(datetime(2026, 12, 25, 7, 0, tzinfo=IST))
    sched, log = _scheduler(clock, calendar)
    assert await sched.run_day(holiday) == []
    assert log == []


async def test_failed_job_is_isolated(calendar: NseCalendar) -> None:
    clock = SimClock(datetime(2026, 12, 7, 9, 0, tzinfo=IST))

    async def boom() -> None:
        raise RuntimeError("feed down")

    async def ok() -> None:
        return None

    sched = AsyncScheduler(clock=clock, is_trading_day=calendar.is_trading_day)
    sched.add(Job("a", time(9, 0), boom))
    sched.add(Job("b", time(9, 0), ok))
    results = {r.name: r for r in await sched.run_day(DAY)}
    assert results["a"].status is JobStatus.FAILED
    assert results["b"].status is JobStatus.OK
