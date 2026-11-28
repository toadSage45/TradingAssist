from __future__ import annotations

import pytest

from tradeassist.adapters.brokers.base import BrokerGateway
from tradeassist.adapters.brokers.paper import PaperBrokerGateway
from tradeassist.domain.money import Paise, Side
from tradeassist.domain.orders import OrderRequest, OrderStatus, OrderType, OrderUpdate


def _limit(cid: str, side: Side, qty: int, price: int) -> OrderRequest:
    return OrderRequest(cid, "INFY", side, qty, OrderType.LIMIT, Paise(price))


def test_paper_gateway_satisfies_protocol() -> None:
    gateway: BrokerGateway = PaperBrokerGateway()
    assert gateway.capabilities.name == "paper"


def test_order_request_validation() -> None:
    with pytest.raises(ValueError, match="quantity"):
        _limit("a", Side.BUY, 0, 100)
    with pytest.raises(ValueError, match="trigger"):
        OrderRequest("a", "INFY", Side.SELL, 1, OrderType.SL_LIMIT, Paise(100))
    with pytest.raises(ValueError, match="<= trigger"):
        OrderRequest("a", "INFY", Side.SELL, 1, OrderType.SL_LIMIT, Paise(101), Paise(100))
    with pytest.raises(ValueError, match="client_order_id"):
        _limit("", Side.BUY, 1, 100)
    with pytest.raises(ValueError, match="limit price"):
        _limit("a", Side.BUY, 1, 0)
    with pytest.raises(ValueError, match=">= trigger"):
        OrderRequest("a", "INFY", Side.BUY, 1, OrderType.SL_LIMIT, Paise(99), Paise(100))
    with pytest.raises(ValueError, match="no trigger"):
        OrderRequest("a", "INFY", Side.BUY, 1, OrderType.LIMIT, Paise(100), Paise(99))


async def test_entry_stop_and_flat() -> None:
    broker = PaperBrokerGateway()
    updates: list[OrderUpdate] = []

    async def record(update: OrderUpdate) -> None:
        updates.append(update)

    broker.subscribe_order_updates(record)
    await broker.place_order(_limit("e1", Side.BUY, 10, 150_000))
    stop = OrderRequest(
        "s1", "INFY", Side.SELL, 10, OrderType.SL_LIMIT, Paise(149_000), Paise(149_200)
    )
    stop_id = await broker.place_order(stop)
    [pos] = await broker.positions()
    assert (pos.net_quantity, pos.average_price_paise) == (10, 150_000)

    await broker.on_price("INFY", 149_500)  # above trigger: nothing
    assert [u.status for u in updates][-1] is OrderStatus.TRIGGER_PENDING
    await broker.on_price("INFY", 149_150)  # crossed
    assert updates[-1].broker_order_id == stop_id
    assert updates[-1].status is OrderStatus.FILLED
    assert await broker.positions() == []


async def test_idempotent_client_order_id() -> None:
    broker = PaperBrokerGateway()
    first = await broker.place_order(_limit("dup", Side.BUY, 1, 100))
    second = await broker.place_order(_limit("dup", Side.BUY, 1, 100))
    assert first == second
    assert len(await broker.order_book()) == 1


async def test_kill_switch_cancels_and_blocks() -> None:
    broker = PaperBrokerGateway()
    stop = OrderRequest("s", "INFY", Side.SELL, 1, OrderType.SL_LIMIT, Paise(90), Paise(95))
    stop_id = await broker.place_order(stop)
    assert await broker.trigger_kill_switch()
    book = {u.broker_order_id: u for u in await broker.order_book()}
    assert book[stop_id].status is OrderStatus.CANCELLED
    rejected = await broker.place_order(_limit("after", Side.BUY, 1, 100))
    book = {u.broker_order_id: u for u in await broker.order_book()}
    assert book[rejected].status is OrderStatus.REJECTED


async def test_cannot_modify_filled_order() -> None:
    broker = PaperBrokerGateway()
    oid = await broker.place_order(_limit("x", Side.BUY, 1, 100))
    with pytest.raises(ValueError, match="already FILLED"):
        await broker.cancel_order(oid)
