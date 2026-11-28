"""Canonical instrument master (Phase 0.7): model, invariant gate and daily diff.

Instruments are keyed by ISIN (symbols change: ZOMATO -> ETERNAL). Only series ``EQ`` with
an active trade status is eligible for intraday (MIS) strategies; BE/BZ/SM/ST are excluded.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from tradeassist.domain.money import Paise

# ISINs that must always be present (RELIANCE, HDFCBANK, TCS).
ANCHOR_ISINS: frozenset[str] = frozenset({"INE002A01018", "INE040A01034", "INE467B01029"})
MIN_EQ_COUNT = 1_800
MAX_DISAPPEARED_FRACTION = 0.05
FO_UNDERLYING_RANGE = (150, 320)


@dataclass(frozen=True, slots=True)
class Instrument:
    isin: str
    symbol: str
    name: str
    series: str
    tick_paise: Paise
    is_fo_underlying: bool
    is_cas_eligible: bool
    trade_active: bool
    fo_lot_size: int | None = None
    upper_circuit_paise: Paise | None = None
    lower_circuit_paise: Paise | None = None
    price_band_pct: int | None = None  # fixed band for non-F&O stocks (sec_list.csv)
    surveillance: str | None = None  # ASM/GSM marker if any
    broker_tokens: Mapping[str, str] = field(default_factory=dict)
    legal_name: str | None = None  # NSE sec_list "Security Name" (what RSS titles use)

    @property
    def mis_eligible(self) -> bool:
        return self.series == "EQ" and self.trade_active and self.surveillance is None


@dataclass(frozen=True, slots=True)
class MasterSnapshot:
    trading_date: date
    instruments: Mapping[str, Instrument]  # by ISIN
    warnings: tuple[str, ...] = ()

    def by_symbol(self) -> dict[str, Instrument]:
        return {i.symbol: i for i in self.instruments.values()}


class MasterGateError(RuntimeError):
    """The new master failed an invariant; keep yesterday's master and alert."""


def check_invariants(new: MasterSnapshot, previous: MasterSnapshot | None) -> None:
    eq = [i for i in new.instruments.values() if i.series == "EQ"]
    problems: list[str] = []
    if len(eq) < MIN_EQ_COUNT:
        problems.append(f"only {len(eq)} EQ instruments (< {MIN_EQ_COUNT})")
    missing = sorted(ANCHOR_ISINS - set(new.instruments))
    if missing:
        problems.append(f"anchor ISINs missing: {missing}")
    bad_tick = [i.symbol for i in eq if i.tick_paise <= 0]
    if bad_tick:
        problems.append(f"non-positive tick for {bad_tick[:5]}")
    fo = sum(1 for i in new.instruments.values() if i.is_fo_underlying)
    low, high = FO_UNDERLYING_RANGE
    if not low <= fo <= high:
        problems.append(f"{fo} F&O underlyings outside sane range {FO_UNDERLYING_RANGE}")
    if previous is not None:
        prev_eq = {i.isin for i in previous.instruments.values() if i.series == "EQ"}
        if prev_eq:
            vanished = len(prev_eq - set(new.instruments)) / len(prev_eq)
            if vanished > MAX_DISAPPEARED_FRACTION:
                problems.append(f"{vanished:.1%} of yesterday's EQ universe disappeared")
    if problems:
        raise MasterGateError("; ".join(problems))


@dataclass(frozen=True, slots=True)
class MasterDiff:
    added: tuple[str, ...]
    removed: tuple[str, ...]
    renamed: tuple[tuple[str, str], ...]  # (old symbol, new symbol)
    series_changes: tuple[tuple[str, str, str], ...]  # (symbol, old, new)
    cas_changes: tuple[tuple[str, bool], ...]  # (symbol, now eligible?)
    tick_changes: tuple[tuple[str, int, int], ...]  # (symbol, old, new)

    @property
    def is_empty(self) -> bool:
        return not any(
            (
                self.added,
                self.removed,
                self.renamed,
                self.series_changes,
                self.cas_changes,
                self.tick_changes,
            )
        )


def diff_masters(old: MasterSnapshot, new: MasterSnapshot) -> MasterDiff:
    o, n = old.instruments, new.instruments
    common = sorted(set(o) & set(n))
    return MasterDiff(
        added=tuple(sorted(n[i].symbol for i in set(n) - set(o))),
        removed=tuple(sorted(o[i].symbol for i in set(o) - set(n))),
        renamed=tuple((o[i].symbol, n[i].symbol) for i in common if o[i].symbol != n[i].symbol),
        series_changes=tuple(
            (n[i].symbol, o[i].series, n[i].series) for i in common if o[i].series != n[i].series
        ),
        cas_changes=tuple(
            (n[i].symbol, n[i].is_cas_eligible)
            for i in common
            if o[i].is_cas_eligible != n[i].is_cas_eligible
        ),
        tick_changes=tuple(
            (n[i].symbol, o[i].tick_paise, n[i].tick_paise)
            for i in common
            if o[i].tick_paise != n[i].tick_paise
        ),
    )


def is_master_current(snapshot: MasterSnapshot | None, trading_date: date) -> bool:
    """08:55 readiness gate: trading needs today's master (yesterday's is only a fallback)."""
    return snapshot is not None and snapshot.trading_date == trading_date
