"""Pre-open derived measures (Phase 1.2 stage 4). Pure arithmetic on integer paise/qty."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PreOpenQuote:
    instrument_key: str
    iep_paise: int | None  # indicative equilibrium price
    final_quantity: int | None  # indicative equilibrium (matched) quantity
    prev_close_paise: int | None
    total_buy_quantity: int | None = None
    total_sell_quantity: int | None = None
    imbalance_quantity: int | None = None
    lower_circuit_paise: int | None = None
    upper_circuit_paise: int | None = None


def gap_pct(iep_paise: int | None, prev_close_paise: int | None) -> float | None:
    if iep_paise is None or not prev_close_paise:
        return None
    return (iep_paise - prev_close_paise) * 100.0 / prev_close_paise


def imbalance_ratio(buy: int | None, sell: int | None) -> float | None:
    """(buy - sell) / (buy + sell) in [-1, 1]; None when either side is unknown."""
    if buy is None or sell is None or buy + sell == 0:
        return None
    return (buy - sell) / (buy + sell)
