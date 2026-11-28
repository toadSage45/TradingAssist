"""Corporate-action back-adjustment (Phase 2.1). Pure; integer paise in, paise out.

* split FV a -> b: prices before the ex-date x (b/a), volume x (a/b);
* bonus x:y (x new for every y held): prices x y/(x+y), volume x (x+y)/y;
* special dividend D: D subtracted from prices before the ex-date (volume unchanged);
* rights: needs the theoretical ex-rights price -> flagged for review, not applied.

Upstox history is already split/bonus adjusted (verified), so callers pass
``already_applied={SPLIT, BONUS}`` for Upstox bars and only dividends are applied here;
NSE bhavcopy is raw and gets everything.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from fractions import Fraction
from typing import TYPE_CHECKING

from tradeassist.domain.corporate_calendar import ActionKind, classify_action, dividend_paise

if TYPE_CHECKING:
    from _typeshed import DataclassInstance

_SPLIT = re.compile(r"FROM\s+(?:RS|RE)\.?\s*([\d.]+).*?TO\s+(?:RS|RE)\.?\s*([\d.]+)", re.I)
_RATIO = re.compile(r"(\d+)\s*:\s*(\d+)")


@dataclass(frozen=True, slots=True)
class Adjustment:
    ex_date: date
    kind: ActionKind
    price_factor: Fraction = Fraction(1)
    volume_factor: Fraction = Fraction(1)
    subtract_paise: int = 0
    needs_review: bool = False


def adjustment_for(ex_date: date, purpose: str, special_only: bool = True) -> Adjustment | None:
    kind = classify_action(purpose)
    if kind is ActionKind.SPLIT:
        m = _SPLIT.search(purpose)
        if not m:
            return Adjustment(ex_date, kind, needs_review=True)
        old, new = Fraction(m.group(1)), Fraction(m.group(2))
        return Adjustment(ex_date, kind, new / old, old / new)
    if kind is ActionKind.BONUS:
        m = _RATIO.search(purpose)
        if not m:
            return Adjustment(ex_date, kind, needs_review=True)
        issued, held = int(m.group(1)), int(m.group(2))
        return Adjustment(
            ex_date, kind, Fraction(held, issued + held), Fraction(issued + held, held)
        )
    if kind is ActionKind.DIVIDEND:
        if special_only and "special" not in purpose.lower():
            return None
        amount = dividend_paise(purpose)
        return Adjustment(ex_date, kind, subtract_paise=amount or 0, needs_review=amount is None)
    if kind in (ActionKind.RIGHTS, ActionKind.DEMERGER):
        return Adjustment(ex_date, kind, needs_review=True)
    return None


def _scale(value: int, factor: Fraction, minus: int) -> int:
    return round(value * factor) - minus


def back_adjust[B: DataclassInstance](
    bars: Sequence[B],
    day_of: Callable[[B], date],
    adjustments: Iterable[Adjustment],
    already_applied: frozenset[ActionKind] = frozenset(),
) -> tuple[list[B], list[Adjustment]]:
    """Return adjusted copies of ``bars`` (dataclasses with integer-paise ``open``, ``high``,
    ``low``, ``close`` and ``volume``) and the adjustments that need manual review."""
    pending = [a for a in adjustments if a.kind not in already_applied]
    review = [a for a in pending if a.needs_review]
    usable = sorted((a for a in pending if not a.needs_review), key=lambda a: a.ex_date)
    out: list[B] = []
    for bar in bars:
        day = day_of(bar)
        factor, vol_factor, minus = Fraction(1), Fraction(1), 0
        for adj in usable:
            if day < adj.ex_date:
                minus = round(minus * adj.price_factor) + adj.subtract_paise
                factor *= adj.price_factor
                vol_factor *= adj.volume_factor
        if factor == 1 and vol_factor == 1 and not minus:
            out.append(bar)
            continue
        prices = {
            f: _scale(getattr(bar, f), factor, minus) for f in ("open", "high", "low", "close")
        }
        out.append(replace(bar, **prices, volume=round(getattr(bar, "volume") * vol_factor)))  # noqa: B009
    return out, review
