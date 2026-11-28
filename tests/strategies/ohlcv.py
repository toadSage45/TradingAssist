"""Hypothesis OHLCV strategies (Phase 0.14).

Invariants of every generated bar: ``low <= min(open, close) <= max(open, close) <= high``,
all prices tick-aligned integer paise, volume >= 0, strictly increasing IST timestamps on a
fixed bar interval. Series include circuit-freeze bars (O=H=L=C, zero range) and gap opens.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from hypothesis import strategies as st

from tradeassist.core.clock import IST

SESSION_START = datetime(2026, 12, 7, 9, 15, tzinfo=IST)


@dataclass(frozen=True, slots=True)
class Bar:
    ts: datetime
    open: int
    high: int
    low: int
    close: int
    volume: int

    def is_valid(self, tick: int) -> bool:
        prices = (self.open, self.high, self.low, self.close)
        return (
            self.low <= min(self.open, self.close) <= max(self.open, self.close) <= self.high
            and all(p > 0 and p % tick == 0 for p in prices)
            and self.volume >= 0
        )


@st.composite
def bars(
    draw: st.DrawFn,
    *,
    tick: int = 5,
    min_bars: int = 1,
    max_bars: int = 75,
    start_price: int | None = None,
    interval: timedelta = timedelta(minutes=5),
) -> list[Bar]:
    """A series of tick-aligned bars starting at 09:15 IST."""
    count = draw(st.integers(min_bars, max_bars))
    price = start_price or draw(st.integers(2_000, 400_000)) // tick * tick
    out: list[Bar] = []
    ts = SESSION_START
    for _ in range(count):
        kind = draw(st.sampled_from(("normal", "normal", "normal", "freeze", "gap")))
        if kind == "gap":  # open away from the previous close by 1-8%
            move = price * draw(st.integers(100, 800)) // 10_000
            price = max(tick, (price + draw(st.sampled_from((-1, 1))) * move) // tick * tick)
        if kind == "freeze":  # upper/lower circuit: no range at all
            out.append(Bar(ts, price, price, price, price, draw(st.integers(0, 1_000))))
        else:
            span = max(1, price // 200 // tick)  # up to ~0.5% per side
            close = max(tick, price + draw(st.integers(-span, span)) * tick)
            high = max(price, close) + draw(st.integers(0, span)) * tick
            low = max(tick, min(price, close) - draw(st.integers(0, span)) * tick)
            out.append(Bar(ts, price, high, low, close, draw(st.integers(0, 5_000_000))))
            price = close
        ts += interval
    return out
