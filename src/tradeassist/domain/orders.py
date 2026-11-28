"""Order domain types (Phase 0.15). There is deliberately no MARKET order type (NSE/MSD/67753)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from tradeassist.domain.money import Paise, Side


class OrderType(StrEnum):
    LIMIT = "LIMIT"
    SL_LIMIT = "SL_LIMIT"


class Product(StrEnum):
    MIS = "MIS"  # intraday


class OrderStatus(StrEnum):
    NEW = "NEW"
    OPEN = "OPEN"
    TRIGGER_PENDING = "TRIGGER_PENDING"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"

    @property
    def is_terminal(self) -> bool:
        return self in (OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.REJECTED)


@dataclass(frozen=True, slots=True)
class OrderRequest:
    client_order_id: str
    symbol: str
    side: Side
    quantity: int
    order_type: OrderType
    limit_paise: Paise
    trigger_paise: Paise | None = None
    product: Product = Product.MIS

    def __post_init__(self) -> None:
        if not self.client_order_id:
            raise ValueError("client_order_id is required (idempotency)")
        if self.quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.limit_paise <= 0:
            raise ValueError("limit price must be positive")
        if self.order_type is OrderType.SL_LIMIT:
            if self.trigger_paise is None or self.trigger_paise <= 0:
                raise ValueError("SL_LIMIT needs a positive trigger price")
            # Buy stop triggers above, sell stop below; limit must not be worse than trigger.
            if self.side is Side.SELL and self.limit_paise > self.trigger_paise:
                raise ValueError("sell SL_LIMIT: limit must be <= trigger")
            if self.side is Side.BUY and self.limit_paise < self.trigger_paise:
                raise ValueError("buy SL_LIMIT: limit must be >= trigger")
        elif self.trigger_paise is not None:
            raise ValueError("LIMIT orders take no trigger price")


@dataclass(frozen=True, slots=True)
class OrderUpdate:
    broker_order_id: str
    client_order_id: str
    status: OrderStatus
    filled_quantity: int
    average_price_paise: Paise | None
    reason: str = ""


@dataclass(frozen=True, slots=True)
class Position:
    symbol: str
    net_quantity: int  # +long / -short
    average_price_paise: Paise


@dataclass(frozen=True, slots=True)
class Funds:
    available_margin_paise: Paise
    used_margin_paise: Paise


class OrderNotOpenError(ValueError):
    """The order is already terminal (broker codes like ORDER_ALREADY_CANCELLED or
    INVALID_ORDER_STATE). For a cancel this means the goal is met: treat it as success and
    do not retry (retries during the 15:15-15:20 CAS window only burn the rate limit)."""
