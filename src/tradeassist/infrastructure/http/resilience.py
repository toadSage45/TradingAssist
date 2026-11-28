"""Clock-native pacing and circuit breaking (no wall-clock libraries, SimClock-testable)."""

from __future__ import annotations

import asyncio
from enum import StrEnum

from tradeassist.core.clock import Clock

_NS_PER_S = 1_000_000_000


class MinIntervalLimiter:
    """At most one request per ``interval_s`` (per key), in arrival order."""

    def __init__(self, clock: Clock, interval_s: float) -> None:
        self._clock = clock
        self._interval_ns = round(interval_s * _NS_PER_S)
        self._next_ns: int | None = None
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = self._clock.monotonic_ns()
            if self._next_ns is not None and self._next_ns > now:
                await self._clock.sleep((self._next_ns - now) / _NS_PER_S)
                now = self._clock.monotonic_ns()
            self._next_ns = now + self._interval_ns


class BreakerState(StrEnum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitOpenError(RuntimeError):
    """The origin failed repeatedly; calls are refused until the cool-down passes."""


class CircuitBreaker:
    def __init__(
        self, clock: Clock, failure_threshold: int = 5, reset_after_s: float = 60.0
    ) -> None:
        self._clock = clock
        self._threshold = failure_threshold
        self._reset_ns = round(reset_after_s * _NS_PER_S)
        self._failures = 0
        self._opened_at_ns: int | None = None
        self._trial_in_flight = False

    @property
    def state(self) -> BreakerState:
        if self._opened_at_ns is None:
            return BreakerState.CLOSED
        if self._clock.monotonic_ns() - self._opened_at_ns >= self._reset_ns:
            return BreakerState.HALF_OPEN
        return BreakerState.OPEN

    def before_call(self) -> None:
        state = self.state
        if state is BreakerState.OPEN or (
            state is BreakerState.HALF_OPEN and self._trial_in_flight
        ):
            raise CircuitOpenError("circuit open")
        if state is BreakerState.HALF_OPEN:
            self._trial_in_flight = True

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at_ns = None
        self._trial_in_flight = False

    def record_failure(self) -> None:
        self._trial_in_flight = False
        if self._opened_at_ns is not None:  # failed trial: open again for a full period
            self._opened_at_ns = self._clock.monotonic_ns()
            return
        self._failures += 1
        if self._failures >= self._threshold:
            self._opened_at_ns = self._clock.monotonic_ns()
