"""Screener factors (Phase 2.2). Pure Python so the execution node needs no numpy.

Prices are integer paise or floats; every factor returns ``None`` when its inputs are
insufficient (NaN in the plan's terms). Formulas follow R2 §4 with corrections C1-C5.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from statistics import median

Number = int | float


# ---- volatility -------------------------------------------------------------------------
def true_ranges(
    highs: Sequence[Number], lows: Sequence[Number], closes: Sequence[Number]
) -> list[float | None]:
    """TA-Lib convention: no true range for the first bar (it has no previous close)."""
    out: list[float | None] = [None]
    for i in range(1, len(closes)):
        prev = closes[i - 1]
        out.append(float(max(highs[i] - lows[i], abs(highs[i] - prev), abs(lows[i] - prev))))
    return out


def wilder_atr(
    highs: Sequence[Number], lows: Sequence[Number], closes: Sequence[Number], period: int = 14
) -> list[float | None]:
    """Wilder ATR with the exact SMA seed: ATR[p] = mean(TR[1..p]); then
    ATR[t] = (ATR[t-1] * (p - 1) + TR[t]) / p. Matches TA-Lib's ATR."""
    tr = true_ranges(highs, lows, closes)
    out: list[float | None] = [None] * len(tr)
    if len(tr) <= period:
        return out
    atr = sum(t for t in tr[1 : period + 1] if t is not None) / period
    out[period] = atr
    for i in range(period + 1, len(tr)):
        value = tr[i]
        assert value is not None  # noqa: S101 - defined for every bar after the first
        atr = (atr * (period - 1) + value) / period
        out[i] = atr
    return out


def atr_pct(atr: float | None, close: Number) -> float | None:
    return None if atr is None or not close else atr * 100.0 / close


# ---- levels and shape ---------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Cpr:
    pivot: float
    bottom: float
    top: float

    @property
    def width_pct(self) -> float:
        return abs(self.top - self.bottom) * 100.0 / self.pivot if self.pivot else math.inf


def cpr(high: Number, low: Number, close: Number) -> Cpr:
    """Standard CPR: P = (H+L+C)/3, BC = (H+L)/2, TC = 2P - BC."""
    pivot = (high + low + close) / 3.0
    bc = (high + low) / 2.0
    return Cpr(pivot, min(bc, 2 * pivot - bc), max(bc, 2 * pivot - bc))


def clv(high: Number, low: Number, close: Number) -> float:
    """Close location value in [0, 1]; a zero-range bar is neutral (0.5)."""
    return 0.5 if high == low else (close - low) / (high - low)


def is_nr7(ranges: Sequence[Number]) -> bool | None:
    """Last range is the narrowest of the last 7 (ties count as narrowest)."""
    if len(ranges) < 7:
        return None
    window = ranges[-7:]
    return window[-1] <= min(window)


def bollinger_bandwidth(closes: Sequence[Number], period: int = 20, k: float = 2.0) -> float | None:
    """(upper - lower) / middle with the population standard deviation."""
    if len(closes) < period:
        return None
    window = closes[-period:]
    mean = sum(window) / period
    if not mean:
        return None
    std = math.sqrt(sum((x - mean) ** 2 for x in window) / period)
    return 2 * k * std / mean


def percentile_rank(history: Sequence[float], value: float) -> float | None:
    """Share of ``history`` that is <= ``value`` (``value`` included), in (0, 1]."""
    if not history:
        return None
    return sum(1 for h in history if h <= value) / len(history)


def is_compressed(
    ranges: Sequence[Number], atr20: float | None, bbw_pct: float | None
) -> bool | None:
    """C5: NR7 and (yesterday's range <= 0.70 x ATR20 or BB-bandwidth pct(100d) <= 0.25).
    Used as a rank factor (0/1), not a hard filter, until validation says otherwise."""
    nr7 = is_nr7(ranges)
    if nr7 is None or atr20 is None:
        return None
    tight_range = ranges[-1] <= 0.70 * atr20
    tight_bands = bbw_pct is not None and bbw_pct <= 0.25
    return nr7 and (tight_range or tight_bands)


# ---- gap, sector and pre-open ----------------------------------------------------------
def gap_pct(price: Number | None, prev_close: Number | None) -> float | None:
    if price is None or not prev_close or price <= 0:
        return None
    return (price - prev_close) * 100.0 / prev_close


GAP_MIN, GAP_MAX, GAP_EXCLUDE = 0.75, 2.50, 3.0


def gap_in_band(gap: float | None) -> bool:
    """0.75 <= |gap| <= 2.50. Above 2.50 is excluded (2.50-3.0 is undefined in R2 -> excluded)."""
    return gap is not None and GAP_MIN <= abs(gap) <= GAP_MAX


def sector_agrees(gap: float | None, sector_gap: float | None) -> bool:
    if gap is None or sector_gap is None or gap == 0:
        return False
    return math.copysign(1, gap) == math.copysign(1, sector_gap) and abs(sector_gap) >= 0.5 * abs(
        gap
    )


def poir(
    buy_qty: int | None,
    sell_qty: int | None,
    imbalance_qty: int | None = None,
    equilibrium_qty: int | None = None,
) -> float | None:
    """C6: (B - S) / (B + S) when both sides are known; otherwise the signed imbalance over
    (IEQ + |IIQ|); otherwise None."""
    if buy_qty is not None and sell_qty is not None and buy_qty + sell_qty > 0:
        return (buy_qty - sell_qty) / (buy_qty + sell_qty)
    if imbalance_qty is not None and equilibrium_qty is not None:
        denom = equilibrium_qty + abs(imbalance_qty)
        return imbalance_qty / denom if denom else None
    return None


POIR_THRESHOLD = 0.30


def poir_contrary(value: float | None, gap: float | None) -> bool:
    """Imbalance at least 0.30 against the gap direction -> exclude."""
    if value is None or gap is None or gap == 0:
        return False
    return abs(value) >= POIR_THRESHOLD and math.copysign(1, value) != math.copysign(1, gap)


# ---- relative strength and breadth -------------------------------------------------------
def returns(closes: Sequence[Number]) -> list[float]:
    return [(b - a) / a for a, b in pairwise(closes) if a]


def beta(stock_returns: Sequence[float], index_returns: Sequence[float]) -> float | None:
    n = min(len(stock_returns), len(index_returns))
    if n < 20:
        return None
    s, m = stock_returns[-n:], index_returns[-n:]
    ms, mm = sum(s) / n, sum(m) / n
    var = sum((x - mm) ** 2 for x in m)
    if not var:
        return None
    return sum((a - ms) * (b - mm) for a, b in zip(s, m, strict=True)) / var


def excess_return_5d(
    stock_closes: Sequence[Number], index_closes: Sequence[Number], beta_60d: float | None
) -> float | None:
    """5-day beta-adjusted excess return vs NIFTY (ranked cross-sectionally later; the
    winsorised z-score in R2 has the same ranks)."""
    if beta_60d is None or len(stock_closes) < 6 or len(index_closes) < 6:
        return None
    rs = (stock_closes[-1] - stock_closes[-6]) / stock_closes[-6]
    ri = (index_closes[-1] - index_closes[-6]) / index_closes[-6]
    return rs - beta_60d * ri


def vwap_nd(
    highs: Sequence[Number],
    lows: Sequence[Number],
    closes: Sequence[Number],
    volumes: Sequence[int],
    days: int = 20,
) -> float | None:
    """N-day VWAP from daily bars using the typical price."""
    if len(closes) < days:
        return None
    tp_vol = sum(
        (hi + lo + cl) / 3.0 * v
        for hi, lo, cl, v in zip(
            highs[-days:], lows[-days:], closes[-days:], volumes[-days:], strict=True
        )
    )
    vol = sum(volumes[-days:])
    return tp_vol / vol if vol else None


def breadth(above: Sequence[bool | None]) -> float | None:
    known = [a for a in above if a is not None]
    return sum(known) / len(known) if known else None


def median_traded_value(
    closes: Sequence[Number], volumes: Sequence[int], days: int = 20
) -> float | None:
    """Median of close x volume over ``days`` (paise if closes are paise)."""
    if len(closes) < days:
        return None
    return median(c * v for c, v in zip(closes[-days:], volumes[-days:], strict=True))


# ---- Stage B: opening candle and volume ------------------------------------------------
RVOL_MIN_DAYS = 15
RVOL_THRESHOLD = 1.80
AUCTION_HAIRCUT = 0.90


@dataclass(frozen=True, slots=True)
class Rvol:
    value: float | None
    valid_days: int
    first_minute_share: float | None
    haircut: bool


def rvol_window(
    today: Mapping[int, int],
    history: Sequence[Mapping[int, int] | None],
    minutes: int = 5,
) -> Rvol:
    """RVOL over the first ``minutes`` minutes since **session open** (bucket keys are minute
    offsets from the calendar's open, so special sessions work). ``history`` holds the last
    20 sessions' buckets with expiry/event days already set to None. A missing minute is not
    zero volume: a day missing any minute of the window is excluded from the median."""
    window = range(minutes)
    cum_today = sum(today.get(m, 0) for m in window)
    baselines = [
        sum(day[m] for m in window)
        for day in history[-20:]
        if day is not None and all(m in day for m in window)
    ]
    first_share = (today.get(0, 0) / cum_today) if cum_today else None
    if len(baselines) < RVOL_MIN_DAYS or any(m not in today for m in window):
        return Rvol(None, len(baselines), first_share, False)
    base = median(baselines)
    if not base:
        return Rvol(None, len(baselines), first_share, False)
    value = cum_today / base
    haircut = first_share is not None and first_share > 0.50
    return Rvol(value * AUCTION_HAIRCUT if haircut else value, len(baselines), first_share, haircut)


@dataclass(frozen=True, slots=True)
class Candle:
    open: Number
    high: Number
    low: Number
    close: Number
    volume: int = 0


def merge_candles(bars: Sequence[Candle]) -> Candle:
    return Candle(
        bars[0].open, max(b.high for b in bars), min(b.low for b in bars), bars[-1].close,
        sum(b.volume for b in bars),
    )  # fmt: skip


def session_vwap(bars: Sequence[Candle]) -> float | None:
    vol = sum(b.volume for b in bars)
    if not vol:
        return None
    return sum((b.high + b.low + b.close) / 3.0 * b.volume for b in bars) / vol


def range_fit(candle: Candle, atr14: float | None) -> float | None:
    return None if not atr14 else (candle.high - candle.low) / atr14


RANGE_FIT_MIN, RANGE_FIT_MAX = 0.25, 0.50
CLV_LONG, CLV_SHORT = 0.70, 0.30


def first_candle_side(candle: Candle, vwap: float | None) -> int:
    """C1 direction rule: +1 long (CLV >= 0.70 and close > VWAP), -1 short (CLV <= 0.30 and
    close < VWAP), 0 otherwise. The ORB break itself is a Phase 3/4 entry event."""
    if vwap is None:
        return 0
    location = clv(candle.high, candle.low, candle.close)
    if location >= CLV_LONG and candle.close > vwap:
        return 1
    if location <= CLV_SHORT and candle.close < vwap:
        return -1
    return 0


def window_return(candle: Candle) -> float | None:
    return (candle.close - candle.open) / candle.open if candle.open else None


def orrs(stock: Candle, sector: Candle) -> float | None:
    """Opening-range relative strength: 5-minute stock return minus sector return."""
    s, x = window_return(stock), window_return(sector)
    return None if s is None or x is None else s - x


VIX_STRESS = 20.0


def regime_allows(
    side: int, nifty_close: float | None, nifty_sma20: float | None, vix: float | None
) -> bool:
    """C2: when India VIX > 20, no longs below NIFTY's 20-day SMA and no shorts above it."""
    if vix is None or nifty_close is None or nifty_sma20 is None or vix <= VIX_STRESS:
        return True
    return not (side > 0 and nifty_close < nifty_sma20) and not (
        side < 0 and nifty_close > nifty_sma20
    )


def sma(values: Sequence[Number], period: int) -> float | None:
    return sum(values[-period:]) / period if len(values) >= period else None
