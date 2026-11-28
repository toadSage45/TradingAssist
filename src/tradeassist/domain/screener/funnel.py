"""WatchlistFunnel (Phase 2.3): Stage A at 09:12:30 and Stage B at 09:20:02.

Stage A reads only the nightly ``SymbolState`` + the pre-open snapshot; Stage B adds the
first five 1-minute bars and RVOL. Both are deterministic: ties break on symbol, outputs
are subsets of their inputs, and fewer than the target count (even zero) is acceptable:
thresholds are never relaxed.

Decisions not fixed by R2 (pre-registered for validation):
* sector gap = median gap of the sector's universe members (>= 3), or the sector index's
  own pre-open gap when provided;
* Stage B "VWAP distance" is scored in the trade direction (further from VWAP = stronger).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from statistics import median

from tradeassist.domain.screener.composite import Scored, composite
from tradeassist.domain.screener.factors import (
    RANGE_FIT_MAX,
    RANGE_FIT_MIN,
    RVOL_THRESHOLD,
    Candle,
    first_candle_side,
    gap_in_band,
    gap_pct,
    merge_candles,
    orrs,
    poir,
    poir_contrary,
    range_fit,
    regime_allows,
    rvol_window,
    sector_agrees,
    session_vwap,
)

MIN_PRICE_PAISE = 100_00  # ₹100
MIN_ATR_PCT = 1.80
MIN_TRADED_VALUE_PAISE = 50 * 10**7 * 100  # ₹50 crore
CIRCUIT_EDGE_PCT = 2.0
STAGE_A_TOP, STAGE_B_TOP = 25, 8
WEIGHTS_A = {
    "gap": 0.25, "poir": 0.15, "compression": 0.15, "sector_rs": 0.15,
    "rs_5d": 0.10, "breadth": 0.10, "cpr_narrow": 0.05, "clv_prev": 0.05,
}  # fmt: skip
WEIGHTS_B = {
    "rvol": 0.30, "orrs": 0.20, "range_fit": 0.15, "catalyst": 0.15, "vwap_dist": 0.10,
    "score_a": 0.10,
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class SymbolState:
    """Nightly precomputed state for one symbol (research node -> execution node)."""

    symbol: str
    isin: str
    sector: str
    prev_close: int  # paise
    atr14: float | None  # paise
    atr14_pct: float | None
    median_traded_value: float | None  # paise, 20-day
    compressed: bool | None
    cpr_width_pct: float | None  # percentile (0-1] of today's CPR width over 20 days
    clv_prev: float
    rs_5d: float | None  # beta-adjusted 5-day excess return vs NIFTY
    above_vwap20: bool | None
    rvol_history: tuple[dict[int, int] | None, ...] = ()  # last 20 sessions, None = excluded day


@dataclass(frozen=True, slots=True)
class PreOpen:
    iep: int | None  # paise; None when there is no equilibrium
    buy_qty: int | None = None
    sell_qty: int | None = None
    imbalance_qty: int | None = None
    equilibrium_qty: int | None = None
    lower_band: int | None = None  # current circuit/operating band from the broker quote (C4)
    upper_band: int | None = None


@dataclass(frozen=True, slots=True)
class Candidate:
    symbol: str
    side: int  # +1 long, -1 short
    score: float
    contributions: dict[str, float]
    factors: dict[str, float | None]


@dataclass(slots=True)
class StageResult:
    stage: str
    candidates: list[Candidate]
    rejected: dict[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def symbols(self) -> list[str]:
        return [c.symbol for c in self.candidates]


def sector_gaps(
    gaps: Mapping[str, float | None], sector_of: Mapping[str, str], min_members: int = 3
) -> dict[str, float]:
    members: dict[str, list[float]] = {}
    for symbol, gap in gaps.items():
        if gap is not None and symbol in sector_of:
            members.setdefault(sector_of[symbol], []).append(gap)
    return {s: median(v) for s, v in sorted(members.items()) if len(v) >= min_members}


def _near_circuit(price: int, pre: PreOpen) -> bool:
    edges = [b for b in (pre.lower_band, pre.upper_band) if b]
    return any(abs(price - edge) * 100.0 / edge <= CIRCUIT_EDGE_PCT for edge in edges)


def stage_a(
    states: Sequence[SymbolState],
    preopen: Mapping[str, PreOpen],
    exclusions: Mapping[str, Sequence[str]],
    sector_index_gaps: Mapping[str, float] | None = None,
    top: int = STAGE_A_TOP,
) -> StageResult:
    gaps = {
        s.symbol: gap_pct(preopen[s.symbol].iep if s.symbol in preopen else None, s.prev_close)
        for s in states
    }
    sectors = dict(sector_gaps(gaps, {s.symbol: s.sector for s in states}))
    sectors.update(sector_index_gaps or {})
    rejected: dict[str, tuple[str, ...]] = {}
    factors: dict[str, dict[str, float | None]] = {}
    sides: dict[str, int] = {}
    for st in sorted(states, key=lambda s: s.symbol):
        pre = preopen.get(st.symbol)
        gap = gaps[st.symbol]
        sector_gap = sectors.get(st.sector)
        value = (
            poir(pre.buy_qty, pre.sell_qty, pre.imbalance_qty, pre.equilibrium_qty) if pre else None
        )
        reasons = [f"EXCLUDED:{r}" for r in exclusions.get(st.symbol, ())]
        if st.prev_close < MIN_PRICE_PAISE:
            reasons.append("PRICE_BELOW_100")
        if st.atr14_pct is None or st.atr14_pct < MIN_ATR_PCT:
            reasons.append("ATR_PCT_LOW")
        if st.median_traded_value is None or st.median_traded_value < MIN_TRADED_VALUE_PAISE:
            reasons.append("LIQUIDITY_LOW")
        if pre is None or gap is None:
            reasons.append("NO_PREOPEN")
        elif not gap_in_band(gap):
            reasons.append("GAP_OUT_OF_BAND")
        if gap is not None and not sector_agrees(gap, sector_gap):
            reasons.append("SECTOR_DISAGREES" if sector_gap is not None else "NO_SECTOR_GAP")
        if poir_contrary(value, gap):
            reasons.append("POIR_CONTRARY")
        if pre is not None and pre.iep is not None and _near_circuit(pre.iep, pre):
            reasons.append("NEAR_CIRCUIT")
        if reasons:
            rejected[st.symbol] = tuple(reasons)
            continue
        if gap is None or sector_gap is None:  # unreachable: both rejected above
            continue
        side = 1 if gap > 0 else -1
        sides[st.symbol] = side
        factors[st.symbol] = {
            "gap": abs(gap),
            "poir": None if value is None else side * value,
            "compression": None if st.compressed is None else float(st.compressed),
            "sector_rs": side * (gap - sector_gap),
            "rs_5d": None if st.rs_5d is None else side * st.rs_5d,
            "breadth": None if st.above_vwap20 is None else float(st.above_vwap20 == (side > 0)),
            "cpr_narrow": None if st.cpr_width_pct is None else 1.0 - st.cpr_width_pct,
            "clv_prev": st.clv_prev if side > 0 else 1.0 - st.clv_prev,
        }
    ranked = composite(factors, WEIGHTS_A)
    keep = ranked[:top]
    for s in ranked[top:]:
        rejected[s.symbol] = ("BELOW_STAGE_A_CUTOFF",)
    return StageResult("A", [_candidate(s, sides, factors) for s in keep], rejected)


def _candidate(
    s: Scored, sides: Mapping[str, int], factors: Mapping[str, dict[str, float | None]]
) -> Candidate:
    return Candidate(s.symbol, sides[s.symbol], s.score, s.contributions, factors[s.symbol])


@dataclass(frozen=True, slots=True)
class OpeningData:
    """Everything Stage B adds at 09:20:02 for one symbol."""

    bars_1m: Sequence[Candle]  # the first five 1-minute bars of the session
    minute_volumes: Mapping[int, int]  # minutes since session open -> volume
    catalyst_bias: float = 0.0  # signed direction x confidence from the morning scorecard


@dataclass(frozen=True, slots=True)
class MarketContext:
    sector_candles: Mapping[str, Candle]  # first 5-minute candle of each sector index
    nifty_close: float | None
    nifty_sma20: float | None
    vix: float | None


def stage_b(
    stage_a_result: StageResult,
    states: Mapping[str, SymbolState],
    opening: Mapping[str, OpeningData],
    market: MarketContext,
    top: int = STAGE_B_TOP,
) -> StageResult:
    rejected: dict[str, tuple[str, ...]] = {}
    factors: dict[str, dict[str, float | None]] = {}
    sides: dict[str, int] = {}
    for cand in stage_a_result.candidates:
        st = states[cand.symbol]
        data = opening.get(cand.symbol)
        reasons: list[str] = []
        if data is None or len(data.bars_1m) < 5:
            rejected[cand.symbol] = ("NO_OPENING_BARS",)
            continue
        candle = merge_candles(list(data.bars_1m[:5]))
        rvol = rvol_window(data.minute_volumes, st.rvol_history)
        fit = range_fit(candle, st.atr14)
        vwap = session_vwap(list(data.bars_1m[:5]))
        side = first_candle_side(candle, vwap)
        sector_candle = market.sector_candles.get(st.sector)
        rel = orrs(candle, sector_candle) if sector_candle else None
        if rvol.value is None or rvol.value < RVOL_THRESHOLD:
            reasons.append("RVOL_LOW" if rvol.value is not None else "RVOL_UNAVAILABLE")
        if fit is None or not RANGE_FIT_MIN <= fit <= RANGE_FIT_MAX:
            reasons.append("RANGE_FIT")
        if side != cand.side:
            reasons.append("DIRECTION_DISAGREES")
        if data.catalyst_bias and math.copysign(1, data.catalyst_bias) != cand.side:
            reasons.append("CATALYST_OPPOSES")
        if rel is None or (cand.side > 0 and rel < 0) or (cand.side < 0 and rel > 0):
            reasons.append("ORRS_OPPOSES" if rel is not None else "NO_SECTOR_CANDLE")
        if not regime_allows(cand.side, market.nifty_close, market.nifty_sma20, market.vix):
            reasons.append("REGIME_BLOCKS_SIDE")
        if reasons:
            rejected[cand.symbol] = tuple(reasons)
            continue
        if fit is None or vwap is None or rel is None:  # unreachable: rejected above
            continue
        sides[cand.symbol] = cand.side
        factors[cand.symbol] = {
            "rvol": rvol.value,
            "orrs": cand.side * rel,
            "range_fit": -abs(fit - (RANGE_FIT_MIN + RANGE_FIT_MAX) / 2),
            "catalyst": cand.side * data.catalyst_bias,
            "vwap_dist": cand.side * (candle.close - vwap) / vwap,
            "score_a": cand.score,
        }
    ranked = composite(factors, WEIGHTS_B)
    for s in ranked[top:]:
        rejected[s.symbol] = ("BELOW_STAGE_B_CUTOFF",)
    return StageResult("B", [_candidate(s, sides, factors) for s in ranked[:top]], rejected)
