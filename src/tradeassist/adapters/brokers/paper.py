"""Minimal in-memory paper broker (Phase 0.15).

Fills marketable LIMIT orders immediately at the limit price, rests SL_LIMIT orders until
``on_price`` crosses the trigger, and tracks positions. The realistic L2 fill model is
Phase 7; this gateway exists for tests and SimClock replays.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from tradeassist.adapters.brokers.base import (
    BrokerCapabilities,
    OrderNotOpenError,
    OrderUpdateCallback,
)
from tradeassist.domain.money import Paise, Side
from tradeassist.domain.orders import (
    Funds,
    OrderRequest,
    OrderStatus,
    OrderType,
    OrderUpdate,
    Position,
)

PAPER_CAPABILITIES = BrokerCapabilities(
    name="paper",
    max_orders_per_second=10,
    max_modifications_per_order=None,
    supports_kill_switch_api=True,
    supports_ioc=False,
)


@dataclass(slots=True)
class _Order:
    broker_id: str
    request: OrderRequest
    status: OrderStatus
    filled: int = 0
    avg_price: Paise | None = None


class PaperBrokerGateway:
    def __init__(self, starting_margin_paise: int = 10_000_000) -> None:
        self._orders: dict[str, _Order] = {}
        self._by_client_id: dict[str, str] = {}
        self._positions: dict[str, tuple[int, int]] = {}  # symbol -> (net qty, cost basis paise)
        self._callbacks: list[OrderUpdateCallback] = []
        self._margin = starting_margin_paise
        self._seq = 0
        self.kill_switch_active = False

    @property
    def capabilities(self) -> BrokerCapabilities:
        return PAPER_CAPABILITIES

    def subscribe_order_updates(self, callback: OrderUpdateCallback) -> None:
        self._callbacks.append(callback)

    async def place_order(self, request: OrderRequest) -> str:
        existing = self._by_client_id.get(request.client_order_id)
        if existing is not None:
            return existing
        self._seq += 1
        broker_id = f"PAPER-{self._seq:06d}"
        self._by_client_id[request.client_order_id] = broker_id
        if self.kill_switch_active:
            order = _Order(broker_id, request, OrderStatus.REJECTED)
            self._orders[broker_id] = order
            await self._emit(order, "kill switch active")
            return broker_id
        if request.order_type is OrderType.LIMIT:
            order = _Order(broker_id, request, OrderStatus.OPEN)
            self._orders[broker_id] = order
            await self._fill(order, request.limit_paise)
        else:
            order = _Order(broker_id, request, OrderStatus.TRIGGER_PENDING)
            self._orders[broker_id] = order
            await self._emit(order)
        return broker_id

    async def on_price(self, symbol: str, ltp_paise: int) -> None:
        """Feed a price; triggers resting stop orders whose trigger is crossed."""
        for order in list(self._orders.values()):
            req = order.request
            if order.status is not OrderStatus.TRIGGER_PENDING or req.symbol != symbol:
                continue
            assert req.trigger_paise is not None  # noqa: S101 - guaranteed by OrderRequest
            crossed = (
                ltp_paise <= req.trigger_paise
                if req.side is Side.SELL
                else (ltp_paise >= req.trigger_paise)
            )
            if crossed:
                await self._fill(order, req.limit_paise)

    async def modify_order(
        self, broker_order_id: str, *, limit_paise: int | None, trigger_paise: int | None
    ) -> None:
        order = self._require_open(broker_order_id)
        order.request = replace(
            order.request,
            limit_paise=Paise(limit_paise)
            if limit_paise is not None
            else order.request.limit_paise,
            trigger_paise=Paise(trigger_paise)
            if trigger_paise is not None
            else order.request.trigger_paise,
        )
        await self._emit(order, "modified")

    async def cancel_order(self, broker_order_id: str) -> None:
        order = self._require_open(broker_order_id)
        order.status = OrderStatus.CANCELLED
        await self._emit(order)

    async def order_book(self) -> list[OrderUpdate]:
        return [self._update(o) for o in self._orders.values()]

    async def positions(self) -> list[Position]:
        return [
            Position(symbol, qty, Paise(abs(cost) // abs(qty)) if qty else Paise(0))
            for symbol, (qty, cost) in sorted(self._positions.items())
            if qty != 0
        ]

    async def funds(self) -> Funds:
        return Funds(Paise(self._margin), Paise(0))

    async def trigger_kill_switch(self) -> bool:
        self.kill_switch_active = True
        for order in self._orders.values():
            if not order.status.is_terminal:
                order.status = OrderStatus.CANCELLED
                await self._emit(order, "kill switch")
        return True

    def _require_open(self, broker_order_id: str) -> _Order:
        order = self._orders.get(broker_order_id)
        if order is None:
            raise KeyError(f"unknown order {broker_order_id}")
        if order.status.is_terminal:
            raise OrderNotOpenError(f"order {broker_order_id} is already {order.status.value}")
        return order

    async def _fill(self, order: _Order, price: Paise) -> None:
        req = order.request
        order.status = OrderStatus.FILLED
        order.filled = req.quantity
        order.avg_price = price
        signed = req.quantity if req.side is Side.BUY else -req.quantity
        qty, cost = self._positions.get(req.symbol, (0, 0))
        new_qty = qty + signed
        if qty == 0 or (qty > 0) == (signed > 0):
            cost += signed * price
        elif new_qty == 0 or (new_qty > 0) != (qty > 0):
            cost = new_qty * price
        else:
            cost = cost * new_qty // qty
        self._positions[req.symbol] = (new_qty, cost)
        await self._emit(order)

    def _update(self, order: _Order, reason: str = "") -> OrderUpdate:
        return OrderUpdate(
            broker_order_id=order.broker_id,
            client_order_id=order.request.client_order_id,
            status=order.status,
            filled_quantity=order.filled,
            average_price_paise=order.avg_price,
            reason=reason,
        )

    async def _emit(self, order: _Order, reason: str = "") -> None:
        update = self._update(order, reason)
        for callback in self._callbacks:
            await callback(update)
