"""Nightly data-quality checks (Phase 2.1, R2 §3.7) on one symbol-day of 1-minute bars."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

from tradeassist.infrastructure.feeds.nse_files import BhavRow
from tradeassist.research.market_data.history import HistBar

REGULAR_SESSION_MINUTES = 375
MIN_BAR_SHARE = 370 / 375
CIRCUIT_RUN_MINUTES = 15
SPIKE_PCT = 20.0
CLOSE_TOLERANCE_PCT = 0.5
VOLUME_TOLERANCE_PCT = 5.0


class Issue(StrEnum):
    FEW_BARS = "FEW_BARS"
    NO_TRADE_BARS = "NO_TRADE_BARS"  # informational: zero-volume minutes are marked, not dropped
    CIRCUIT_LOCKED = "CIRCUIT_LOCKED"
    SPIKE_WITHOUT_ACTION = "SPIKE_WITHOUT_ACTION"
    OHLC_INVALID = "OHLC_INVALID"
    CLOSE_MISMATCH = "CLOSE_MISMATCH"
    VOLUME_MISMATCH = "VOLUME_MISMATCH"


BLOCKING = frozenset(
    {Issue.FEW_BARS, Issue.OHLC_INVALID, Issue.CLOSE_MISMATCH, Issue.VOLUME_MISMATCH,
     Issue.SPIKE_WITHOUT_ACTION}
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class DayQuality:
    symbol: str
    issues: tuple[tuple[Issue, str], ...]

    @property
    def usable(self) -> bool:
        return not any(issue in BLOCKING for issue, _ in self.issues)


def check_day(
    symbol: str,
    bars: Sequence[HistBar],
    *,
    expected_minutes: int = REGULAR_SESSION_MINUTES,
    prev_close: int | None = None,
    bhav: BhavRow | None = None,
    has_corporate_action: bool = False,
    price_scale: float = 1.0,  # Upstox price / raw bhavcopy price (split/bonus adjusted history)
) -> DayQuality:
    issues: list[tuple[Issue, str]] = []
    if len(bars) < expected_minutes * MIN_BAR_SHARE:
        issues.append((Issue.FEW_BARS, f"{len(bars)}/{expected_minutes}"))
    bad = [b for b in bars if not b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high]
    if bad:
        issues.append((Issue.OHLC_INVALID, f"{len(bad)} bars, first {bad[0].ts:%H:%M}"))
    zero = sum(1 for b in bars if b.volume == 0)
    if zero:
        issues.append((Issue.NO_TRADE_BARS, str(zero)))
    run = longest = 0
    for prev, cur in pairwise(bars):
        flat = cur.high == cur.low == prev.close
        run = run + 1 if flat else 0
        longest = max(longest, run)
    if longest >= CIRCUIT_RUN_MINUTES:
        issues.append((Issue.CIRCUIT_LOCKED, f"{longest} flat minutes"))
    if bars and prev_close and not has_corporate_action:
        move = abs(bars[-1].close - prev_close) * 100.0 / prev_close
        if move > SPIKE_PCT:
            issues.append((Issue.SPIKE_WITHOUT_ACTION, f"{move:.1f}%"))
    if bars and bhav is not None:
        close = bars[-1].close / price_scale
        diff = abs(close - bhav.close) * 100.0 / bhav.close if bhav.close else 0.0
        if diff > CLOSE_TOLERANCE_PCT:
            issues.append((Issue.CLOSE_MISMATCH, f"{diff:.2f}%"))
        volume = sum(b.volume for b in bars) * price_scale
        vdiff = abs(volume - bhav.volume) * 100.0 / bhav.volume if bhav.volume else 0.0
        if vdiff > VOLUME_TOLERANCE_PCT:
            issues.append((Issue.VOLUME_MISMATCH, f"{vdiff:.2f}%"))
    return DayQuality(symbol, tuple(issues))
