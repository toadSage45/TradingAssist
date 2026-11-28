"""Rank-based composite (R2 §5): per-factor cross-sectional percentile ranks, NaN factors
drop out and the remaining weights are renormalised; ties are broken by symbol."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


def pct_ranks(values: Mapping[str, float | None]) -> dict[str, float]:
    """pandas ``rank(pct=True)`` (average method) over the non-None values."""
    known = sorted((v, s) for s, v in values.items() if v is not None)
    n = len(known)
    out: dict[str, float] = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and known[j + 1][0] == known[i][0]:
            j += 1
        avg_rank = (i + j + 2) / 2  # 1-based ranks i+1..j+1
        for k in range(i, j + 1):
            out[known[k][1]] = avg_rank / n
        i = j + 1
    return out


@dataclass(frozen=True, slots=True)
class Scored:
    symbol: str
    score: float
    contributions: dict[str, float]  # factor -> weighted points (sums to score)


def composite(
    factors: Mapping[str, Mapping[str, float | None]], weights: Mapping[str, float]
) -> list[Scored]:
    """``factors[symbol][name]`` already signed toward the trade direction (higher = better).
    Returns symbols sorted by (-score, symbol)."""
    ranks = {name: pct_ranks({s: f.get(name) for s, f in factors.items()}) for name in weights}
    out = []
    for symbol in factors:
        available = {n: w for n, w in weights.items() if symbol in ranks[n]}
        total = sum(available.values())
        if not total:
            out.append(Scored(symbol, 0.0, {}))
            continue
        contrib = {n: 100.0 * w * ranks[n][symbol] / total for n, w in available.items()}
        out.append(Scored(symbol, sum(contrib.values()), contrib))
    return sorted(out, key=lambda s: (-s.score, s.symbol))
