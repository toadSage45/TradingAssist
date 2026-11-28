"""Money and price arithmetic.

Prices, limits, fills and balances are integer **paise** (1 INR = 100 paise). ``Decimal``
is used only inside the statutory-charge calculator; floats never touch money.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import NewType

from tradeassist.config.market_rules import EquityIntradayFees

Paise = NewType("Paise", int)

_PAISE_PER_RUPEE = 100
_ONE_PAISA = Decimal("0.01")


def paise(rupees: str | Decimal | int) -> Paise:
    """Convert rupees (as text, Decimal or int, never float) to paise, exactly."""
    value = Decimal(rupees) * _PAISE_PER_RUPEE
    if value != value.to_integral_value():
        raise ValueError(f"{rupees!r} has sub-paisa precision")
    return Paise(int(value))


def to_rupees(amount: int) -> Decimal:
    return (Decimal(amount) / _PAISE_PER_RUPEE).quantize(_ONE_PAISA)


def format_inr(amount: int) -> str:
    """Display helper only: ``12345`` -> ``"₹123.45"``."""
    rupees = to_rupees(amount)
    sign = "-" if rupees < 0 else ""
    return f"{sign}₹{abs(rupees):,.2f}"


class Rounding(StrEnum):
    DOWN = "down"
    UP = "up"
    NEAREST = "nearest"


class Side(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


def round_to_tick(price: int, tick: int, mode: Rounding) -> Paise:
    """Round a price in paise onto the tick grid. NEAREST rounds half away from zero."""
    if tick <= 0:
        raise ValueError("tick must be positive")
    if price < 0:
        raise ValueError("price must be non-negative")
    down = price - price % tick
    if down == price:
        return Paise(price)
    if mode is Rounding.DOWN:
        return Paise(down)
    if mode is Rounding.UP:
        return Paise(down + tick)
    return Paise(down + tick if (price - down) * 2 >= tick else down)


def marketable_limit(reference: int, buffer_bps: int, tick: int, side: Side) -> Paise:
    """Limit price that stays marketable: buys round up, sells round down.

    ``buffer_bps`` is the slippage allowance in basis points over/under ``reference``.
    """
    if buffer_bps < 0:
        raise ValueError("buffer_bps must be non-negative")
    if side is Side.BUY:
        raw = reference + (reference * buffer_bps + 9_999) // 10_000
        return round_to_tick(raw, tick, Rounding.UP)
    raw = reference - (reference * buffer_bps) // 10_000
    return round_to_tick(max(raw, tick), tick, Rounding.DOWN)


@dataclass(frozen=True, slots=True)
class ChargeBreakdown:
    """Round-trip charges in paise; components rounded half-up to the paisa."""

    brokerage: Paise
    stt: Paise
    exchange_txn: Paise
    sebi_fee: Paise
    stamp: Paise
    gst: Paise

    @property
    def total(self) -> Paise:
        return Paise(
            self.brokerage + self.stt + self.exchange_txn + self.sebi_fee + self.stamp + self.gst
        )


@dataclass(frozen=True, slots=True)
class BrokerageSchedule:
    """Per executed order: ``min(rate * turnover, cap)``."""

    rate: Decimal
    cap_paise: int


def _round_paise(rupees: Decimal) -> Paise:
    return Paise(int((rupees * _PAISE_PER_RUPEE).quantize(Decimal(1), rounding=ROUND_HALF_UP)))


def equity_intraday_charges(
    buy_turnover: int,
    sell_turnover: int,
    fees: EquityIntradayFees,
    brokerage: BrokerageSchedule,
) -> ChargeBreakdown:
    """Round-trip intraday (MIS) charges for one buy leg and one sell leg.

    Turnovers are in paise. GST applies to brokerage + exchange charge + SEBI fee, never
    to STT or stamp duty (0B V23).
    """
    if buy_turnover < 0 or sell_turnover < 0:
        raise ValueError("turnover must be non-negative")
    buy = Decimal(buy_turnover) / _PAISE_PER_RUPEE
    sell = Decimal(sell_turnover) / _PAISE_PER_RUPEE
    cap = Decimal(brokerage.cap_paise) / _PAISE_PER_RUPEE
    total = buy + sell

    brokerage_rs = min(buy * brokerage.rate, cap) + min(sell * brokerage.rate, cap)
    exchange_rs = total * fees.exchange_txn
    sebi_rs = total * fees.sebi_fee
    gst_rs = (brokerage_rs + exchange_rs + sebi_rs) * fees.gst

    return ChargeBreakdown(
        brokerage=_round_paise(brokerage_rs),
        stt=_round_paise(sell * fees.stt_sell),
        exchange_txn=_round_paise(exchange_rs),
        sebi_fee=_round_paise(sebi_rs),
        stamp=_round_paise(buy * fees.stamp_buy),
        gst=_round_paise(gst_rs),
    )
