"""Broker gateway contract (Phase 0.15). Every live adapter and the paper gateway implement it.

Market orders cannot be expressed: ``OrderRequest`` only supports LIMIT and SL_LIMIT.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from tradeassist.domain.orders import (
    Funds,
    OrderNotOpenError,
    OrderRequest,
    OrderUpdate,
    Position,
)

__all__ = ["BrokerCapabilities", "BrokerGateway", "OrderNotOpenError", "OrderUpdateCallback"]

OrderUpdateCallback = Callable[[OrderUpdate], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class BrokerCapabilities:
    name: str
    max_orders_per_second: int
    max_modifications_per_order: int | None
    supports_kill_switch_api: bool
    supports_ioc: bool


class BrokerGateway(Protocol):
    @property
    def capabilities(self) -> BrokerCapabilities: ...

    async def place_order(self, request: OrderRequest) -> str:
        """Place a LIMIT or SL_LIMIT order. Returns the broker order id. Idempotent on
        ``client_order_id``: re-sending the same id returns the existing order."""
        ...

    async def modify_order(
        self, broker_order_id: str, *, limit_paise: int | None, trigger_paise: int | None
    ) -> None: ...

    async def cancel_order(self, broker_order_id: str) -> None: ...

    async def order_book(self) -> list[OrderUpdate]: ...

    async def positions(self) -> list[Position]: ...

    async def funds(self) -> Funds: ...

    def subscribe_order_updates(self, callback: OrderUpdateCallback) -> None: ...

    async def trigger_kill_switch(self) -> bool:
        """Activate the broker-side kill switch if the broker has one. Returns False if not
        supported (the internal cancel-all-and-flatten routine is then the only one)."""
        ...
