from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from tradeassist.core.events import Event, Priority, TypedEventBus


@dataclass(frozen=True)
class Tick(Event):
    PRIORITY: ClassVar[Priority] = Priority.P2_MARKET
    n: int


@dataclass(frozen=True)
class KillSwitch(Event):
    PRIORITY: ClassVar[Priority] = Priority.P0_CRITICAL
    reason: str


@dataclass(frozen=True)
class Snapshot(Event):
    PRIORITY: ClassVar[Priority] = Priority.P3_TELEMETRY
    n: int


async def test_kill_switch_preempts_queued_ticks() -> None:
    bus = TypedEventBus()
    seen: list[str] = []

    async def on_tick(e: Tick) -> None:
        seen.append(f"tick{e.n}")

    async def on_kill(e: KillSwitch) -> None:
        seen.append("KILL")

    bus.subscribe(Tick, on_tick)
    bus.subscribe(KillSwitch, on_kill)
    for i in range(100):
        await bus.publish(Tick(i))
    await bus.publish(KillSwitch("test"))
    assert await bus.drain() == 101
    assert seen[0] == "KILL"
    assert seen[1:] == [f"tick{i}" for i in range(100)]


async def test_market_queue_drops_oldest_and_telemetry_drops_newest() -> None:
    bus = TypedEventBus(capacity={Priority.P2_MARKET: 2, Priority.P3_TELEMETRY: 2})
    ticks: list[int] = []
    snaps: list[int] = []

    async def on_tick(e: Tick) -> None:
        ticks.append(e.n)

    async def on_snap(e: Snapshot) -> None:
        snaps.append(e.n)

    bus.subscribe(Tick, on_tick)
    bus.subscribe(Snapshot, on_snap)
    for i in range(3):
        await bus.publish(Tick(i))
        await bus.publish(Snapshot(i))
    await bus.drain()
    assert ticks == [1, 2]
    assert snaps == [0, 1]
    assert bus.stats.dropped[Priority.P2_MARKET] == 1
    assert bus.stats.dropped[Priority.P3_TELEMETRY] == 1


async def test_handler_failures_are_isolated_and_critical_ones_reported() -> None:
    reported: list[str] = []

    async def hook(event: Event, exc: BaseException) -> None:
        reported.append(f"{type(event).__name__}:{exc}")

    bus = TypedEventBus(on_critical_failure=hook)
    delivered: list[str] = []

    async def bad(e: Event) -> None:
        raise RuntimeError("boom")

    async def good_kill(e: KillSwitch) -> None:
        delivered.append("kill")

    async def good_snap(e: Snapshot) -> None:
        delivered.append("snap")

    bus.subscribe(Event, bad)  # base-class subscriber receives everything
    bus.subscribe(KillSwitch, good_kill)
    bus.subscribe(Snapshot, good_snap)
    await bus.publish(KillSwitch("x"))
    await bus.publish(Snapshot(1))
    await bus.drain()
    assert sorted(delivered) == ["kill", "snap"]
    assert reported == ["KillSwitch:boom"]  # P3 failure counted but not escalated
    assert bus.stats.handler_errors == 2
