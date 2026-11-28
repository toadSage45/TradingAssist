"""Watchdogs (Phase 0.10): event-loop lag, tick silence, error bursts, clock skew.

Each ``observe_*`` method is pure decision + side effect (metric, latch, callback) so it can
be unit-tested with a SimClock; the ``run_*`` loops only sample and call them. An external
systemd timer probing ``/healthz`` every 15 s covers the case where this process is wedged.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum

import structlog

from tradeassist.core import metrics
from tradeassist.core.clock import Clock
from tradeassist.core.halt import HaltLatch, HaltReason

log = structlog.get_logger(__name__)
_NS_PER_S = 1_000_000_000


class Verdict(StrEnum):
    OK = "OK"
    WARN = "WARN"
    RECONNECT = "RECONNECT"
    BLOCK_ENTRIES = "BLOCK_ENTRIES"
    HALT = "HALT"


@dataclass(frozen=True, slots=True)
class WatchdogThresholds:
    lag_warn_s: float = 0.25
    lag_halt_s: float = 1.0
    tick_reconnect_s: float = 15.0
    tick_block_s: float = 60.0
    skew_halt_s: float = 0.100
    error_burst_count: int = 20
    error_burst_window_s: float = 60.0


Callback = Callable[[], Awaitable[None]]


async def _noop() -> None:
    return None


class Watchdog:
    def __init__(
        self,
        clock: Clock,
        latch: HaltLatch,
        thresholds: WatchdogThresholds | None = None,
        *,
        on_reconnect: Callback = _noop,
        on_block_entries: Callback = _noop,
    ) -> None:
        self._clock = clock
        self._latch = latch
        self.t = thresholds or WatchdogThresholds()
        self._on_reconnect = on_reconnect
        self._on_block_entries = on_block_entries
        self._errors: deque[int] = deque()
        self._last_tick_ns: int | None = None
        self._reconnect_requested = False
        self.entries_blocked = False

    # ---- event-loop lag ---------------------------------------------------------------
    async def observe_lag(self, lag_s: float) -> Verdict:
        metrics.EVENT_LOOP_LAG.set(lag_s)
        if lag_s > self.t.lag_halt_s:
            await self._latch.halt(
                HaltReason.CRITICAL_HANDLER_FAILURE, f"event-loop lag {lag_s:.3f}s"
            )
            return Verdict.HALT
        if lag_s > self.t.lag_warn_s:
            log.warning("event_loop_lag", lag_s=lag_s)
            return Verdict.WARN
        return Verdict.OK

    async def run_lag_probe(self, interval_s: float = 0.5) -> None:
        while True:
            start = self._clock.monotonic_ns()
            await self._clock.sleep(interval_s)
            elapsed = (self._clock.monotonic_ns() - start) / _NS_PER_S
            await self.observe_lag(max(0.0, elapsed - interval_s))

    # ---- tick silence -----------------------------------------------------------------
    def on_tick(self) -> None:
        self._last_tick_ns = self._clock.monotonic_ns()
        self._reconnect_requested = False

    async def observe_tick_silence(self, in_continuous_session: bool) -> Verdict:
        if not in_continuous_session or self._last_tick_ns is None:
            return Verdict.OK
        age = (self._clock.monotonic_ns() - self._last_tick_ns) / _NS_PER_S
        metrics.WS_LAST_TICK_AGE.set(age)
        if age > self.t.tick_block_s:
            if not self.entries_blocked:
                self.entries_blocked = True
                log.error("tick_silence_block_entries", age_s=age)
                await self._on_block_entries()
            return Verdict.BLOCK_ENTRIES
        if age > self.t.tick_reconnect_s:
            if not self._reconnect_requested:
                self._reconnect_requested = True
                log.warning("tick_silence_reconnect", age_s=age)
                await self._on_reconnect()
            return Verdict.RECONNECT
        return Verdict.OK

    def clear_entry_block(self) -> None:
        """Called once ticks have resumed and the feed is confirmed healthy."""
        self.entries_blocked = False

    # ---- 429 / error bursts -----------------------------------------------------------
    async def observe_error(self) -> Verdict:
        now = self._clock.monotonic_ns()
        horizon = now - round(self.t.error_burst_window_s * _NS_PER_S)
        self._errors.append(now)
        while self._errors and self._errors[0] < horizon:
            self._errors.popleft()
        if len(self._errors) >= self.t.error_burst_count:
            if not self.entries_blocked:
                self.entries_blocked = True
                log.error("broker_error_burst", count=len(self._errors))
                await self._on_block_entries()
            return Verdict.BLOCK_ENTRIES
        return Verdict.OK

    # ---- clock skew -------------------------------------------------------------------
    async def observe_skew(self, offset_s: float | None) -> Verdict:
        """``None`` means chrony could not be read: fail closed."""
        if offset_s is None or abs(offset_s) > self.t.skew_halt_s:
            detail = "chrony unreadable" if offset_s is None else f"offset {offset_s * 1000:.1f} ms"
            await self._latch.halt(HaltReason.CLOCK_SKEW, detail)
            return Verdict.HALT
        return Verdict.OK


_CHRONY_SYSTEM_TIME = re.compile(
    r"^System time\s*:\s*([0-9.]+)\s+seconds\s+(fast|slow)\s+of\s+NTP time", re.MULTILINE
)


def parse_chrony_tracking(text: str) -> float | None:
    """Offset in seconds from ``chronyc tracking`` (positive = local clock fast)."""
    match = _CHRONY_SYSTEM_TIME.search(text)
    if match is None:
        return None
    value = float(match.group(1))
    return value if match.group(2) == "fast" else -value
