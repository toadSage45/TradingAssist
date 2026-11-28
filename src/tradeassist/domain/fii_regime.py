"""Deterministic FII participant regime (Phase 1.5, R1 §6 formula with 1A-bis changes).

Factors (DII stock futures and raw index-options OI are deliberately excluded):

1. FII index-futures long % (±2)
2. 5-day change in FII net index futures, contracts (±2)
3. 3-day FII cash flow, ₹ crore, confirmed by total institutional flow (±1)
4. FII-minus-client long-% spread (±1)

The score is halved on monthly expiry (T) and the day before (rollover). RISK_ON >= 3,
RISK_OFF <= -3. **Cash factor source:** Upstox FII/DII API, history only from
2026-04-01, so earlier dates run ``OI_ONLY`` (factor 3 dropped, same thresholds).

Thresholds are UNVERIFIED (R1): until back-tested on 2-3 years of participant-OI files the
regime contributes at most half of its share of the confluence score (Phase 4).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class Regime(StrEnum):
    RISK_ON = "RISK_ON"
    RISK_OFF = "RISK_OFF"
    NEUTRAL = "NEUTRAL"


class RegimeMode(StrEnum):
    FULL = "FULL"
    OI_ONLY = "OI_ONLY"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"


@dataclass(frozen=True, slots=True)
class IndexFuturesOI:
    fii_long: int
    fii_short: int
    client_long: int
    client_short: int


@dataclass(frozen=True, slots=True)
class CashFlowDay:
    fii_net_cr: float
    dii_net_cr: float


@dataclass(frozen=True, slots=True)
class RegimeThresholds:
    long_pct_strong: float = 0.60
    long_pct_mild: float = 0.50
    short_pct_mild: float = 0.40
    short_pct_strong: float = 0.30
    net_change_mild: int = 10_000
    net_change_strong: int = 25_000
    cash_3d_cr: float = 2_500.0
    spread: float = 0.15
    regime_score: int = 3


@dataclass(frozen=True, slots=True)
class RegimeResult:
    regime: Regime
    mode: RegimeMode
    score: int
    fii_long_pct: float | None = None
    fii_net_5d_change: int | None = None
    fii_cash_3d_cr: float | None = None
    fii_minus_client: float | None = None
    damped: bool = False


def _long_pct(long: int, short: int) -> float:
    return long / max(long + short, 1)


def compute_fii_regime(
    oi_history: Sequence[IndexFuturesOI],
    cash_history: Sequence[CashFlowDay] | None,
    is_expiry_or_rollover: bool,
    t: RegimeThresholds | None = None,
) -> RegimeResult:
    """``oi_history``: oldest first, >= 6 trading days. ``cash_history``: oldest first, >= 3
    days, or None/short when no compliant cash data exists for the period (OI-only)."""
    t = t or RegimeThresholds()
    if len(oi_history) < 6:
        return RegimeResult(Regime.NEUTRAL, RegimeMode.INSUFFICIENT_HISTORY, 0)
    today, five_ago = oi_history[-1], oi_history[-6]
    long_pct = _long_pct(today.fii_long, today.fii_short)
    net_change = (today.fii_long - today.fii_short) - (five_ago.fii_long - five_ago.fii_short)
    spread = long_pct - _long_pct(today.client_long, today.client_short)

    score = 0
    if long_pct >= t.long_pct_strong:
        score += 2
    elif long_pct >= t.long_pct_mild:
        score += 1
    elif long_pct <= t.short_pct_strong:
        score -= 2
    elif long_pct <= t.short_pct_mild:
        score -= 1

    if net_change >= t.net_change_strong:
        score += 2
    elif net_change >= t.net_change_mild:
        score += 1
    elif net_change <= -t.net_change_strong:
        score -= 2
    elif net_change <= -t.net_change_mild:
        score -= 1

    mode = RegimeMode.OI_ONLY
    cash_3d: float | None = None
    if cash_history is not None and len(cash_history) >= 3:
        mode = RegimeMode.FULL
        last3 = cash_history[-3:]
        cash_3d = sum(d.fii_net_cr for d in last3)
        institutional = sum(d.fii_net_cr + d.dii_net_cr for d in last3)
        if cash_3d >= t.cash_3d_cr and institutional > 0:
            score += 1
        elif cash_3d <= -t.cash_3d_cr and institutional < 0:
            score -= 1

    if spread >= t.spread:
        score += 1
    elif spread <= -t.spread:
        score -= 1

    if is_expiry_or_rollover:
        score = int(score * 0.5)  # truncates toward zero, as in R1
    if score >= t.regime_score:
        regime = Regime.RISK_ON
    elif score <= -t.regime_score:
        regime = Regime.RISK_OFF
    else:
        regime = Regime.NEUTRAL
    return RegimeResult(
        regime,
        mode,
        score,
        round(long_pct, 3),
        net_change,
        None if cash_3d is None else round(cash_3d, 1),
        round(spread, 3),
        is_expiry_or_rollover,
    )
