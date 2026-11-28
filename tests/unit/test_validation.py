from __future__ import annotations

import random
import time
from datetime import date
from pathlib import Path

import orjson
import pytest

from tradeassist.domain.screener.factors import Candle
from tradeassist.research.validation import (
    circular_block_bootstrap,
    deflated_sharpe,
    lift,
    prereg_hash,
    preregister,
    primary_target,
    spearman,
    top_k_precision,
    walk_forward,
)


def test_preregistration_is_order_independent_and_logged(tmp_path: Path) -> None:
    a = {"gap": [0.75, 2.5], "rvol": 1.8, "variant": "compression_rank"}
    assert prereg_hash(a) == prereg_hash(dict(reversed(list(a.items()))))
    log = tmp_path / "prereg.jsonl"
    d1 = preregister(log, a, "2026-11-28T18:00:00+05:30")
    preregister(log, {**a, "variant": "compression_hard_filter"}, "2026-11-28T18:01:00+05:30")
    rows = [orjson.loads(line) for line in log.read_bytes().splitlines()]
    assert next(r["sha256"] for r in rows) == d1
    assert len(rows) == 2


def test_block_bootstrap_ci() -> None:
    rng = random.Random(3)
    positive = [0.02 + rng.gauss(0, 0.01) for _ in range(250)]
    lo, hi = circular_block_bootstrap(positive)
    assert 0 < lo < sum(positive) / 250 < hi
    assert circular_block_bootstrap(positive) == (lo, hi)  # fixed seed -> reproducible
    noise = [rng.gauss(0, 0.01) for _ in range(250)]
    lo2, hi2 = circular_block_bootstrap(noise)
    assert lo2 < 0 < hi2


def test_rank_ic_precision_lift() -> None:
    assert spearman(
        {"a": 1, "b": 2, "c": 3, "d": 4}, {"a": 10, "b": 20, "c": 30, "d": 40}
    ) == pytest.approx(1.0)
    assert spearman({"a": 1, "b": 2, "c": 3}, {"a": 3, "b": 2, "c": 1}) == pytest.approx(-1.0)
    assert spearman({"a": 1}, {"a": 1}) is None
    assert top_k_precision(["a", "b", "c"], {"a": True, "c": True}, 2) == 0.5
    assert lift(0.30, 0.20) == pytest.approx(1.5)


def test_deflated_sharpe() -> None:
    single = deflated_sharpe(0.10, 500, 1, 0.0)
    assert single > 0.98  # SR 0.1/day over 500 days, one trial: clearly positive
    many = deflated_sharpe(0.10, 500, 200, 0.0025)
    assert many < single  # trying 200 variants deflates it


def test_walk_forward_windows() -> None:
    windows = walk_forward(date(2024, 1, 1), date(2025, 7, 1))
    assert [(w.train_start, w.train_end, w.test_end) for w in windows] == [
        (date(2024, 1, 1), date(2024, 7, 1), date(2024, 10, 1)),
        (date(2024, 4, 1), date(2024, 10, 1), date(2025, 1, 1)),
        (date(2024, 7, 1), date(2025, 1, 1), date(2025, 4, 1)),
        (date(2024, 10, 1), date(2025, 4, 1), date(2025, 7, 1)),
    ]


def test_primary_target() -> None:
    up = [Candle(100, 101, 99.8, 100.8), Candle(100.8, 103.2, 100.5, 103.0)]
    assert primary_target(up, side=1, atr14=2.5) is True  # MFE 3.2, CLV 0.93
    assert primary_target(up, side=1, atr14=4.0) is False  # MFE < ATR
    assert primary_target(up, side=-1, atr14=0.1) is False  # closes at the top: bad for shorts
    assert primary_target([], side=1, atr14=1.0) is None


@pytest.mark.benchmark
def test_stage_a_b_latency_200_symbols() -> None:
    """Plan 2.6: Stage A + B on 200 symbols well under 1 s (pure Python on the VM)."""
    from tests.unit.test_screener_funnel import HISTORY, _bars, _opening, pre, state
    from tradeassist.domain.screener.factors import Candle as C
    from tradeassist.domain.screener.funnel import MarketContext, stage_a, stage_b

    rng = random.Random(9)
    sectors = ["BANK", "IT", "AUTO", "PHARMA", "FMCG", "METAL", "ENERGY", "REALTY"]
    states = [state(f"S{i:03d}", sectors[i % 8], rvol_history=HISTORY) for i in range(200)]
    preopen = {s.symbol: pre(rng.choice([1, -1]) * rng.uniform(0.8, 2.4)) for s in states}
    market = MarketContext({s: C(100, 101, 99, 100.5) for s in sectors}, 24_600, 24_500, 15.0)
    start = time.perf_counter()
    a = stage_a(states, preopen, {})
    opening = {
        c.symbol: _opening(_bars(101_500, [101_800, 102_000, 102_200, 102_350, 102_450], spread=10))
        for c in a.candidates
    }
    stage_b(a, {s.symbol: s for s in states}, opening, market)
    elapsed = time.perf_counter() - start
    assert elapsed < 1.0, elapsed
