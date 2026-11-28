"""Injectable clocks.

Every component gets time from a :class:`Clock`. ``RealClock`` is used live and in
paper trading; ``SimClock`` drives tests, replays and backtests with virtual time,
so the same code runs everywhere. This module is the only place allowed to read the
wall clock (enforced by ``scripts/ast_guardrails.py``).
"""

from __future__ import annotations

import asyncio
import heapq
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from typing import Protocol, runtime_checkable
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

_NS_PER_S = 1_000_000_000
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def ns_to_utc(ns: int) -> datetime:
    """Convert integer epoch nanoseconds to an aware UTC datetime without float loss."""
    seconds, rem_ns = divmod(ns, _NS_PER_S)
    return _EPOCH + timedelta(seconds=seconds, microseconds=rem_ns // 1_000)


def utc_to_ns(dt: datetime) -> int:
    """Convert an aware datetime to integer epoch nanoseconds (microsecond precision)."""
    if dt.tzinfo is None:
        raise ValueError("naive datetime: an aware datetime is required")
    delta = dt.astimezone(UTC) - _EPOCH
    return (delta.days * 86_400 + delta.seconds) * _NS_PER_S + delta.microseconds * 1_000


@runtime_checkable
class Clock(Protocol):
    """Source of time for all TradeAssist components."""

    def timestamp_ns(self) -> int:
        """Epoch nanoseconds (wall/virtual time)."""
        ...

    def monotonic_ns(self) -> int:
        """Monotonic nanoseconds, for rate limiters, timeouts and watchdogs."""
        ...

    def now_utc(self) -> datetime: ...

    def now_ist(self) -> datetime: ...

    def today_ist(self) -> date: ...

    async def sleep(self, seconds: float) -> None: ...

    async def sleep_until(self, when: datetime) -> None: ...

    def schedule_at(
        self, when: datetime, coro_fn: Callable[[], Awaitable[None]]
    ) -> asyncio.Task[None]: ...


class _ClockBase:
    """Shared behaviour built on ``timestamp_ns`` and ``sleep``."""

    def timestamp_ns(self) -> int:
        raise NotImplementedError

    async def sleep(self, seconds: float) -> None:
        raise NotImplementedError

    def now_utc(self) -> datetime:
        return ns_to_utc(self.timestamp_ns())

    def now_ist(self) -> datetime:
        return self.now_utc().astimezone(IST)

    def today_ist(self) -> date:
        return self.now_ist().date()

    async def sleep_until(self, when: datetime) -> None:
        if when.tzinfo is None:
            raise ValueError("naive datetime: an aware datetime is required")
        delay_ns = utc_to_ns(when) - self.timestamp_ns()
        if delay_ns > 0:
            await self.sleep(delay_ns / _NS_PER_S)
        else:
            await asyncio.sleep(0)

    def schedule_at(
        self, when: datetime, coro_fn: Callable[[], Awaitable[None]]
    ) -> asyncio.Task[None]:
        if when.tzinfo is None:
            raise ValueError("naive datetime: an aware datetime is required")

        async def _runner() -> None:
            await self.sleep_until(when)
            await coro_fn()

        return asyncio.create_task(_runner())


class RealClock(_ClockBase):
    """Wall-clock time. The only legitimate reader of ``time.time_ns``."""

    def timestamp_ns(self) -> int:
        return time.time_ns()

    def monotonic_ns(self) -> int:
        return time.monotonic_ns()

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(max(0.0, seconds))


class SimClock(_ClockBase):
    """Deterministic virtual clock.

    Sleepers park on a min-heap keyed by ``(wake_ns, seq)`` (FIFO on ties). Time only
    moves when :meth:`advance_to` / :meth:`advance` is called; each wake-up is followed
    by draining the event loop until it is quiescent, so coroutines that await several
    times before sleeping again are fully processed before time moves further.
    """

    _MAX_DRAIN_YIELDS = 100_000

    def __init__(self, start: datetime) -> None:
        self._now_ns = utc_to_ns(start)
        self._seq = 0
        self._waiters: list[tuple[int, int, asyncio.Future[None]]] = []

    def timestamp_ns(self) -> int:
        return self._now_ns

    def monotonic_ns(self) -> int:
        return self._now_ns

    @property
    def pending_sleepers(self) -> int:
        return sum(1 for _, _, fut in self._waiters if not fut.done())

    async def sleep(self, seconds: float) -> None:
        if seconds <= 0:
            await asyncio.sleep(0)
            return
        wake_ns = self._now_ns + round(seconds * _NS_PER_S)
        fut: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._seq += 1
        heapq.heappush(self._waiters, (wake_ns, self._seq, fut))
        await fut

    async def advance(self, seconds: float) -> None:
        await self.advance_to(ns_to_utc(self._now_ns + round(seconds * _NS_PER_S)))

    async def advance_to(self, target: datetime) -> None:
        target_ns = utc_to_ns(target)
        if target_ns < self._now_ns:
            raise ValueError("SimClock cannot move backward")
        await self._drain()
        while self._waiters and self._waiters[0][0] <= target_ns:
            wake_ns, _, fut = heapq.heappop(self._waiters)
            if fut.done():  # cancelled sleeper
                continue
            self._now_ns = wake_ns
            fut.set_result(None)
            await self._drain()
        self._now_ns = target_ns
        await self._drain()

    async def _drain(self) -> None:
        """Yield until the running loop has no ready callbacks left."""
        loop = asyncio.get_running_loop()
        for _ in range(self._MAX_DRAIN_YIELDS):
            await asyncio.sleep(0)
            ready = getattr(loop, "_ready", None)
            if not ready:
                return
        raise RuntimeError("SimClock drain did not reach quiescence (busy loop?)")
