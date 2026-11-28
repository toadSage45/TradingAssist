"""Nightly screener state (Phase 2.4): per-symbol inputs for Stage A/B, computed on the
research node from adjusted daily bars and the lake's opening-minute volumes.

**Point-in-time:** the state for trading day ``as_of`` uses only bars dated before it;
``tests/unit/test_screener_state.py`` proves this by truncation equivalence.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from tradeassist.domain.screener.factors import (
    atr_pct,
    beta,
    bollinger_bandwidth,
    clv,
    cpr,
    excess_return_5d,
    is_compressed,
    median_traded_value,
    percentile_rank,
    returns,
    vwap_nd,
    wilder_atr,
)
from tradeassist.domain.screener.funnel import SymbolState

MIN_HISTORY_DAYS = 21


@dataclass(frozen=True, slots=True)
class DailyBar:
    day: date
    open: int  # paise, adjusted
    high: int
    low: int
    close: int
    volume: int


def build_state(
    symbol: str,
    isin: str,
    sector: str,
    daily: Sequence[DailyBar],
    nifty: Sequence[tuple[date, float]],
    opening_volumes: Mapping[date, dict[int, int]],
    as_of: date,
    excluded_days: frozenset[date] = frozenset(),
) -> SymbolState | None:
    bars = sorted((b for b in daily if b.day < as_of), key=lambda b: b.day)
    if len(bars) < MIN_HISTORY_DAYS:
        return None
    highs = [b.high for b in bars]
    lows = [b.low for b in bars]
    closes = [b.close for b in bars]
    volumes = [b.volume for b in bars]
    last = bars[-1]
    atr14 = wilder_atr(highs, lows, closes, 14)[-1]
    atr20 = wilder_atr(highs, lows, closes, 20)[-1]
    ranges = [h - lo for h, lo in zip(highs, lows, strict=True)]
    bbw_series = [bollinger_bandwidth(closes[: i + 1]) for i in range(len(closes))][-100:]
    known_bbw = [b for b in bbw_series if b is not None]
    bbw_pct = percentile_rank(known_bbw, known_bbw[-1]) if len(known_bbw) >= 100 else None
    widths = [cpr(b.high, b.low, b.close).width_pct for b in bars[-20:]]
    cpr_pct = percentile_rank(widths, widths[-1]) if len(widths) == 20 else None
    index = sorted(((d, c) for d, c in nifty if d < as_of), key=lambda x: x[0])
    index_by_day = dict(index)
    aligned = [(b.close, index_by_day[b.day]) for b in bars if b.day in index_by_day]
    stock_aligned = [a for a, _ in aligned]
    index_aligned = [b for _, b in aligned]
    beta_60 = beta(returns(stock_aligned[-61:]), returns(index_aligned[-61:]))
    vwap20 = vwap_nd(highs, lows, closes, volumes, 20)
    sessions = [b.day for b in bars][-20:]
    history = tuple(None if d in excluded_days else opening_volumes.get(d) for d in sessions)
    return SymbolState(
        symbol=symbol,
        isin=isin,
        sector=sector,
        prev_close=last.close,
        atr14=atr14,
        atr14_pct=atr_pct(atr14, last.close),
        median_traded_value=median_traded_value(closes, volumes, 20),
        compressed=is_compressed(ranges, atr20, bbw_pct),
        cpr_width_pct=cpr_pct,
        clv_prev=clv(last.high, last.low, last.close),
        rs_5d=excess_return_5d(stock_aligned, index_aligned, beta_60),
        above_vwap20=None if vwap20 is None else last.close > vwap20,
        rvol_history=history,
    )
