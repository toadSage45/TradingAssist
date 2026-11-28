"""Clock-driven async job scheduler (Phase 0.5).

Jobs fire at IST wall times through the injected :class:`Clock`, so the same schedule
runs live (``RealClock``) and in replays/backtests (``SimClock``). APScheduler was
rejected because it binds to the real wall clock.

Misfire policy: a job found more than ``misfire_grace_s`` late is skipped and recorded,
except ``safety`` jobs (square-off, flat check), which always run, immediately.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import StrEnum

from tradeassist.core.clock import IST, Clock


class JobStatus(StrEnum):
    OK = "OK"
    FAILED = "FAILED"
    SKIPPED_MISFIRE = "SKIPPED_MISFIRE"


@dataclass(frozen=True, slots=True)
class Job:
    name: str
    at: time
    action: Callable[[], Awaitable[None]]
    trading_days_only: bool = True
    misfire_grace_s: float = 60.0
    safety: bool = False

    def __post_init__(self) -> None:
        if self.at.tzinfo is not None:
            raise ValueError("Job.at must be a naive IST wall time")
        if self.misfire_grace_s < 0:
            raise ValueError("misfire_grace_s must be non-negative")


@dataclass(frozen=True, slots=True)
class JobRun:
    name: str
    scheduled_for: datetime
    started_at: datetime | None
    status: JobStatus
    error: str | None = None


@dataclass(slots=True)
class AsyncScheduler:
    clock: Clock
    is_trading_day: Callable[[date], bool]
    jobs: list[Job] = field(default_factory=list)

    def add(self, job: Job) -> None:
        if any(existing.name == job.name for existing in self.jobs):
            raise ValueError(f"duplicate job name {job.name!r}")
        self.jobs.append(job)

    def jobs_for(self, day: date) -> list[Job]:
        trading = self.is_trading_day(day)
        selected = [j for j in self.jobs if trading or not j.trading_days_only]
        return sorted(selected, key=lambda j: (j.at, j.name))

    async def run_day(self, day: date) -> list[JobRun]:
        """Run every job due on ``day``; returns one record per job, in schedule order."""
        jobs = self.jobs_for(day)
        tasks = [asyncio.create_task(self._run_job(job, day)) for job in jobs]
        return list(await asyncio.gather(*tasks))

    async def run(self, first_day: date, days: int) -> list[JobRun]:
        runs: list[JobRun] = []
        for offset in range(days):
            runs.extend(await self.run_day(first_day + timedelta(days=offset)))
        return runs

    async def _run_job(self, job: Job, day: date) -> JobRun:
        due = datetime.combine(day, job.at, tzinfo=IST)
        now = self.clock.now_utc()
        late_s = (now - due).total_seconds()
        if late_s > job.misfire_grace_s and not job.safety:
            return JobRun(job.name, due, None, JobStatus.SKIPPED_MISFIRE, f"{late_s:.1f}s late")
        if late_s < 0:
            await self.clock.sleep_until(due)
        started = self.clock.now_ist()
        try:
            await job.action()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            return JobRun(job.name, due, started, JobStatus.FAILED, repr(exc))
        return JobRun(job.name, due, started, JobStatus.OK)
