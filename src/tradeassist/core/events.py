"""In-process typed event bus with strict priority preemption (Phase 0.9).

Four bounded queues, always drained highest-priority first:

* ``P0_CRITICAL``  kill switch, risk breach, fill, reject: never dropped (publisher waits)
* ``P1_EXECUTION`` order intents/updates, session phases: back-pressure (publisher waits)
* ``P2_MARKET``    ticks, bars: drop-oldest when full (stale data is worthless)
* ``P3_TELEMETRY`` metrics/UI snapshots: drop-newest when full

Each subscriber call is isolated: a failing handler never stops dispatch. An unhandled
failure in a P0/P1 handler is reported to ``on_critical_failure`` (wired to the halt latch).
"""

from __future__ import annotations

import asyncio
import collections
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, ClassVar, TypeVar


class Priority(IntEnum):
    P0_CRITICAL = 0
    P1_EXECUTION = 1
    P2_MARKET = 2
    P3_TELEMETRY = 3


class Event:
    """Base class. Subclasses set ``PRIORITY`` and are usually frozen dataclasses."""

    PRIORITY: ClassVar[Priority] = Priority.P3_TELEMETRY


E = TypeVar("E", bound=Event)
Handler = Callable[[Any], Awaitable[None]]
CriticalFailureHook = Callable[[Event, BaseException], Awaitable[None]]

DEFAULT_CAPACITY: dict[Priority, int] = {
    Priority.P0_CRITICAL: 1_024,
    Priority.P1_EXECUTION: 4_096,
    Priority.P2_MARKET: 16_384,
    Priority.P3_TELEMETRY: 8_192,
}


@dataclass(slots=True)
class BusStats:
    published: dict[Priority, int] = field(default_factory=lambda: dict.fromkeys(Priority, 0))
    dropped: dict[Priority, int] = field(default_factory=lambda: dict.fromkeys(Priority, 0))
    handler_errors: int = 0


class TypedEventBus:
    def __init__(
        self,
        on_critical_failure: CriticalFailureHook | None = None,
        capacity: dict[Priority, int] | None = None,
    ) -> None:
        self._capacity = {**DEFAULT_CAPACITY, **(capacity or {})}
        self._queues: dict[Priority, collections.deque[Event]] = {
            p: collections.deque() for p in Priority
        }
        self._subscribers: dict[type[Event], list[Handler]] = {}
        self._on_critical_failure = on_critical_failure
        self._has_items = asyncio.Event()
        self._space = asyncio.Condition()
        self.stats = BusStats()

    def subscribe(self, event_type: type[E], handler: Callable[[E], Awaitable[None]]) -> None:
        self._subscribers.setdefault(event_type, []).append(handler)

    def depth(self, priority: Priority) -> int:
        return len(self._queues[priority])

    async def publish(self, event: Event) -> None:
        priority = event.PRIORITY
        queue = self._queues[priority]
        capacity = self._capacity[priority]
        if priority <= Priority.P1_EXECUTION:
            async with self._space:
                await self._space.wait_for(lambda: len(queue) < capacity)
                queue.append(event)
        elif len(queue) >= capacity:
            self.stats.dropped[priority] += 1
            if priority is Priority.P2_MARKET:
                queue.popleft()
                queue.append(event)
            # P3: drop the newest (this event)
        else:
            queue.append(event)
        self.stats.published[priority] += 1
        self._has_items.set()

    def _next(self) -> Event | None:
        for priority in Priority:
            queue = self._queues[priority]
            if queue:
                return queue.popleft()
        return None

    async def dispatch_once(self) -> bool:
        """Dispatch the single highest-priority pending event. Returns False if idle."""
        event = self._next()
        if event is None:
            self._has_items.clear()
            return False
        if event.PRIORITY <= Priority.P1_EXECUTION:
            async with self._space:
                self._space.notify_all()
        for handler in self._handlers_for(event):
            try:
                await handler(event)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.stats.handler_errors += 1
                if event.PRIORITY <= Priority.P1_EXECUTION and self._on_critical_failure:
                    await self._on_critical_failure(event, exc)
        return True

    async def drain(self) -> int:
        """Dispatch until all queues are empty; returns the number dispatched."""
        count = 0
        while await self.dispatch_once():
            count += 1
        return count

    async def run(self) -> None:
        """Dispatcher loop for production use (cancel to stop)."""
        while True:
            await self._has_items.wait()
            await self.drain()

    def _handlers_for(self, event: Event) -> list[Handler]:
        handlers: list[Handler] = []
        for cls in type(event).__mro__:
            if isinstance(cls, type) and issubclass(cls, Event):
                handlers.extend(self._subscribers.get(cls, ()))
        return handlers
