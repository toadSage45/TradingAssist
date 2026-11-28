"""Graceful SIGTERM sequence (Phase 0.10), bounded to 30 s inside ``stop_grace_period: 35s``.

Order: block entries -> cancel working *entry* orders (paced, broker-side stop-losses stay)
-> wait for fill callbacks -> flush the audit log -> close WS/DB/Valkey -> stop the log
listener. Every step has its own deadline on the injected Clock and a failing step never
prevents the later ones; the report says what happened.
"""

from __future__ import annotations

import asyncio
import signal
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

import structlog

from tradeassist.core.clock import Clock

log = structlog.get_logger(__name__)
_NS_PER_S = 1_000_000_000

Step = Callable[[], Awaitable[object]]


class StepStatus(StrEnum):
    OK = "OK"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    SKIPPED = "SKIPPED"  # overall budget exhausted


@dataclass(frozen=True, slots=True)
class ShutdownStep:
    name: str
    action: Step
    timeout_s: float


@dataclass(slots=True)
class ShutdownReport:
    results: list[tuple[str, StepStatus]] = field(default_factory=list)
    elapsed_s: float = 0.0

    @property
    def clean(self) -> bool:
        return all(status is StepStatus.OK for _, status in self.results)


async def run_with_deadline(clock: Clock, action: Step, timeout_s: float) -> StepStatus:
    """Race ``action`` against ``clock.sleep`` (works under SimClock, unlike asyncio.timeout)."""
    work = asyncio.ensure_future(action())
    timer = asyncio.ensure_future(clock.sleep(timeout_s))
    try:
        done, _ = await asyncio.wait({work, timer}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        timer.cancel()
    if work not in done:
        work.cancel()
        return StepStatus.TIMED_OUT
    if work.exception() is not None:
        log.error("shutdown_step_failed", exc_info=work.exception())
        return StepStatus.FAILED
    return StepStatus.OK


class ShutdownCoordinator:
    def __init__(self, clock: Clock, steps: Sequence[ShutdownStep], budget_s: float = 30.0) -> None:
        self._clock = clock
        self._steps = tuple(steps)
        self._budget_ns = round(budget_s * _NS_PER_S)
        self._started = asyncio.Event()
        self._report: ShutdownReport | None = None

    @property
    def requested(self) -> bool:
        return self._started.is_set()

    async def wait_requested(self) -> None:
        await self._started.wait()

    def request(self) -> None:
        self._started.set()

    def install_signal_handlers(self, loop: asyncio.AbstractEventLoop) -> None:
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, self.request)

    async def run(self) -> ShutdownReport:
        if self._report is not None:  # idempotent: a second SIGTERM does not restart it
            return self._report
        self._started.set()
        report = self._report = ShutdownReport()
        start = self._clock.monotonic_ns()
        for step in self._steps:
            remaining = (self._budget_ns - (self._clock.monotonic_ns() - start)) / _NS_PER_S
            if remaining <= 0:
                report.results.append((step.name, StepStatus.SKIPPED))
                continue
            status = await run_with_deadline(
                self._clock, step.action, min(step.timeout_s, remaining)
            )
            log.info("shutdown_step", step=step.name, status=status.value)
            report.results.append((step.name, status))
        report.elapsed_s = (self._clock.monotonic_ns() - start) / _NS_PER_S
        return report
