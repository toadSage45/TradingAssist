"""Validation primitives for the screener (Phase 2.5; the Phase 6 runner composes them).

* pre-registration: SHA-256 of the canonical spec, appended to a JSONL log before a test;
* paired circular block bootstrap (20-day blocks, 2,000 reps, fixed seed) for 95 % CIs;
* daily rank-IC (Spearman), top-k precision and lift vs a baseline;
* Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014);
* walk-forward windows (6-month train / 3-month test, rolling by 3);
* the primary target: MFE in the gap direction >= 1.0 x ATR14 **and** session CLV after
  09:20 >= 0.60.
"""

from __future__ import annotations

import hashlib
import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import NormalDist, mean

import orjson

from tradeassist.domain.screener.composite import pct_ranks
from tradeassist.domain.screener.factors import Candle

EULER_GAMMA = 0.5772156649015329


def prereg_hash(spec: Mapping[str, object]) -> str:
    return hashlib.sha256(orjson.dumps(spec, option=orjson.OPT_SORT_KEYS)).hexdigest()


def preregister(log: Path, spec: Mapping[str, object], registered_at: str) -> str:
    """Append the spec and its hash; every variant ever tried stays in the log."""
    digest = prereg_hash(spec)
    with log.open("ab") as fh:
        fh.write(orjson.dumps({"sha256": digest, "at": registered_at, "spec": spec}) + b"\n")
    return digest


def circular_block_bootstrap(
    values: Sequence[float],
    block: int = 20,
    reps: int = 2000,
    seed: int = 20261128,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """CI for the mean of a (paired-difference) daily series, preserving autocorrelation."""
    n = len(values)
    if n == 0:
        raise ValueError("empty series")
    rng = random.Random(seed)  # noqa: S311 - reproducible resampling, not security
    blocks = math.ceil(n / block)
    stats = []
    for _ in range(reps):
        sample: list[float] = []
        for _ in range(blocks):
            start = rng.randrange(n)
            sample.extend(values[(start + i) % n] for i in range(block))
        stats.append(sum(sample[:n]) / n)
    stats.sort()
    lo = stats[int(alpha / 2 * reps)]
    hi = stats[min(reps - 1, int((1 - alpha / 2) * reps))]
    return lo, hi


def spearman(x: Mapping[str, float], y: Mapping[str, float]) -> float | None:
    keys = sorted(set(x) & set(y))
    if len(keys) < 3:
        return None
    rx = pct_ranks({k: x[k] for k in keys})
    ry = pct_ranks({k: y[k] for k in keys})
    mx, my = mean(rx.values()), mean(ry.values())
    cov = sum((rx[k] - mx) * (ry[k] - my) for k in keys)
    vx = math.sqrt(sum((rx[k] - mx) ** 2 for k in keys))
    vy = math.sqrt(sum((ry[k] - my) ** 2 for k in keys))
    return cov / (vx * vy) if vx and vy else None


def top_k_precision(ranked: Sequence[str], hits: Mapping[str, bool], k: int) -> float | None:
    top = list(ranked[:k])
    return sum(hits.get(s, False) for s in top) / len(top) if top else None


def lift(strategy_rate: float, baseline_rate: float) -> float | None:
    return strategy_rate / baseline_rate if baseline_rate else None


def deflated_sharpe(
    sharpe: float,
    n_obs: int,
    n_trials: int,
    trial_sharpe_var: float,
    skew: float = 0.0,
    kurtosis: float = 3.0,
) -> float:
    """P(true SR > 0) after selecting the best of ``n_trials`` (per-period Sharpe units)."""
    nd = NormalDist()
    if n_trials > 1:
        sd = math.sqrt(trial_sharpe_var)
        sr0 = sd * (
            (1 - EULER_GAMMA) * nd.inv_cdf(1 - 1 / n_trials)
            + EULER_GAMMA * nd.inv_cdf(1 - 1 / (n_trials * math.e))
        )
    else:
        sr0 = 0.0
    denom = math.sqrt(1 - skew * sharpe + (kurtosis - 1) / 4 * sharpe**2)
    return nd.cdf((sharpe - sr0) * math.sqrt(n_obs - 1) / denom)


def _add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    return date(day.year + month // 12, month % 12 + 1, 1)


@dataclass(frozen=True, slots=True)
class Window:
    train_start: date
    train_end: date  # exclusive
    test_end: date  # exclusive


def walk_forward(
    start: date, end: date, train_months: int = 6, test_months: int = 3, step_months: int = 3
) -> list[Window]:
    first = date(start.year, start.month, 1)
    out: list[Window] = []
    cursor = first
    while True:
        train_end = _add_months(cursor, train_months)
        test_end = _add_months(train_end, test_months)
        if test_end > end:
            return out
        out.append(Window(cursor, train_end, test_end))
        cursor = _add_months(cursor, step_months)


def primary_target(
    after_0920: Sequence[Candle], side: int, atr14: float, entry: float | None = None
) -> bool | None:
    """MFE in the trade direction >= 1.0 x ATR14 and session CLV (09:20-15:30) >= 0.60."""
    if not after_0920 or not atr14:
        return None
    ref = entry if entry is not None else after_0920[0].open
    high = max(b.high for b in after_0920)
    low = min(b.low for b in after_0920)
    close = after_0920[-1].close
    mfe = (high - ref) if side > 0 else (ref - low)
    location = 0.5 if high == low else (close - low) / (high - low)
    directional = location if side > 0 else 1 - location
    return mfe >= atr14 and directional >= 0.60
