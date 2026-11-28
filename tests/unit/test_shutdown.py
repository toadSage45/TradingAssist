from __future__ import annotations

import asyncio
import itertools
from datetime import datetime

from tradeassist.adapters.brokers.paper import PaperBrokerGateway
from tradeassist.application.order_cancel import cancel_paced
from tradeassist.core.clock import IST, SimClock
from tradeassist.core.shutdown import ShutdownCoordinator, ShutdownStep, StepStatus
from tradeassist.domain.money import Paise, Side
from tradeassist.domain.orders import OrderRequest, OrderStatus, OrderType

START = datetime(2026, 12, 7, 14, 0, tzinfo=IST)


async def test_steps_run_in_order_with_deadlines() -> None:
    clock = SimClock(START)
    order: list[str] = []

    async def quick() -> None:
        order.append("quick")

    async def hang() -> None:
        order.append("hang")
        await clock.sleep(100)

    async def boom() -> None:
        order.append("boom")
        raise RuntimeError("db gone")

    coordinator = ShutdownCoordinator(
        clock,
        [
            ShutdownStep("block_entries", quick, 1),
            ShutdownStep("wait_fills", hang, 10),
            ShutdownStep("flush_audit", boom, 5),
            ShutdownStep("close", quick, 5),
        ],
    )
    run = asyncio.create_task(coordinator.run())
    await clock.advance(11)
    report = await run
    assert order == ["quick", "hang", "boom", "quick"]
    assert report.results == [
        ("block_entries", StepStatus.OK),
        ("wait_fills", StepStatus.TIMED_OUT),
        ("flush_audit", StepStatus.FAILED),
        ("close", StepStatus.OK),
    ]
    assert not report.clean
    assert report.elapsed_s == 10.0
    assert await coordinator.run() is report  # idempotent


async def test_budget_exhaustion_skips_remaining_steps() -> None:
    clock = SimClock(START)

    async def slow() -> None:
        await clock.sleep(60)

    async def never() -> None:
        raise AssertionError("must not run")

    coordinator = ShutdownCoordinator(
        clock, [ShutdownStep("a", slow, 60), ShutdownStep("b", never, 5)], budget_s=30
    )
    run = asyncio.create_task(coordinator.run())
    await clock.advance(31)
    report = await run
    assert report.results == [("a", StepStatus.TIMED_OUT), ("b", StepStatus.SKIPPED)]


async def test_sigterm_cancels_entries_and_keeps_stops() -> None:
    """Chaos test 2 (in-process): working entries cancelled at <= 8/s, stop-losses kept."""
    clock = SimClock(START)
    broker = PaperBrokerGateway()
    entry_ids = [
        await broker.place_order(
            OrderRequest(
                f"entry-{i}",
                "INFY",
                Side.BUY,
                1,
                OrderType.SL_LIMIT,
                Paise(151_000),
                Paise(150_900),
            )
        )
        for i in range(10)
    ]
    stop_id = await broker.place_order(
        OrderRequest(
            "stop-1", "RELIANCE", Side.SELL, 5, OrderType.SL_LIMIT, Paise(149_000), Paise(149_200)
        )
    )
    await broker.cancel_order(entry_ids[3])  # already cancelled -> counts as success
    stamps: list[int] = []

    async def cancel(order_id: str) -> None:
        stamps.append(clock.monotonic_ns())
        await broker.cancel_order(order_id)

    outcome: dict[str, tuple[list[str], list[str]]] = {}

    async def cancel_entries() -> None:
        outcome["r"] = await cancel_paced(clock, cancel, entry_ids)

    coordinator = ShutdownCoordinator(clock, [ShutdownStep("cancel_entries", cancel_entries, 15)])
    run = asyncio.create_task(coordinator.run())
    await clock.advance(5)
    report = await run
    assert report.clean
    assert report.elapsed_s < 5
    cancelled, failed = outcome["r"]
    assert sorted(cancelled) == sorted(entry_ids)
    assert failed == []
    gaps = [b - a for a, b in itertools.pairwise(stamps)]
    assert min(gaps) >= 125_000_000  # 8 per second
    book = {u.broker_order_id: u.status for u in await broker.order_book()}
    assert book[stop_id] is OrderStatus.TRIGGER_PENDING
    assert all(book[i] is OrderStatus.CANCELLED for i in entry_ids)


async def test_request_flag() -> None:
    coordinator = ShutdownCoordinator(SimClock(START), [])
    assert not coordinator.requested
    coordinator.request()
    await coordinator.wait_requested()
    assert coordinator.requested
