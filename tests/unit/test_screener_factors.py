from __future__ import annotations

import itertools
import math

import numpy as np
import pytest
import talib
from hypothesis import given, settings

from tests.strategies.ohlcv import Bar, bars
from tradeassist.domain.screener.composite import composite, pct_ranks
from tradeassist.domain.screener.factors import (
    Candle,
    beta,
    bollinger_bandwidth,
    clv,
    cpr,
    excess_return_5d,
    first_candle_side,
    gap_in_band,
    gap_pct,
    is_compressed,
    is_nr7,
    median_traded_value,
    merge_candles,
    orrs,
    percentile_rank,
    poir,
    poir_contrary,
    range_fit,
    regime_allows,
    rvol_window,
    sector_agrees,
    session_vwap,
    vwap_nd,
    wilder_atr,
)


def test_atr_hand_computed() -> None:
    highs = [10, 11, 12, 11, 13]
    lows = [9, 10, 10, 10, 11]
    closes = [10, 11, 11, 10, 12]
    # TR: -, max(1,1,0)=1, max(2,1,1)=2, max(1,0,1)=1, max(2,3,1)=3 ; period 3
    atr = wilder_atr(highs, lows, closes, period=3)
    assert atr[:3] == [None, None, None]
    assert atr[3] == pytest.approx((1 + 2 + 1) / 3)
    assert atr[4] == pytest.approx((4 / 3 * 2 + 3) / 3)


@settings(max_examples=60, deadline=None)
@given(bars(tick=5, min_bars=20, max_bars=75))
def test_atr_matches_talib(series: list[Bar]) -> None:
    h = np.array([b.high for b in series], dtype=float)
    lo = np.array([b.low for b in series], dtype=float)
    c = np.array([b.close for b in series], dtype=float)
    ours = wilder_atr(list(h), list(lo), list(c), 14)
    oracle = talib.ATR(h, lo, c, timeperiod=14)
    for a, b in zip(ours, oracle, strict=True):
        if a is None:
            assert math.isnan(b)
        else:
            assert a == pytest.approx(b, abs=1e-9)


def test_cpr_clv_nr7() -> None:
    level = cpr(110, 100, 104)
    assert level.pivot == pytest.approx(104.6667, abs=1e-4)
    assert (level.bottom, level.top) == pytest.approx((104.3333, 105.0), abs=1e-3)  # TC = 2P - BC
    assert level.width_pct == pytest.approx(0.6667 / 104.6667 * 100, abs=1e-3)
    assert clv(110, 100, 108) == pytest.approx(0.8)
    assert clv(100, 100, 100) == 0.5
    assert is_nr7([5, 6, 7, 8, 9, 6, 4]) is True
    assert is_nr7([5, 6, 7, 8, 9, 6, 7]) is False
    assert is_nr7([1, 2]) is None


def test_bollinger_and_compression() -> None:
    closes = [100.0] * 19 + [110.0]
    bbw = bollinger_bandwidth(closes)
    std = math.sqrt((19 * 0.5**2 + 9.5**2) / 20)
    assert bbw == pytest.approx(4 * std / 100.5)
    assert percentile_rank([0.1, 0.2, 0.3, 0.4], 0.2) == 0.5
    ranges = [10, 12, 11, 13, 12, 11, 6]
    assert is_compressed(ranges, atr20=10.0, bbw_pct=0.9) is True  # NR7 and 6 <= 7
    assert is_compressed(ranges, atr20=5.0, bbw_pct=0.9) is False
    assert is_compressed(ranges, atr20=5.0, bbw_pct=0.2) is True
    assert is_compressed(ranges, atr20=None, bbw_pct=0.2) is None


def test_gap_and_sector_rules() -> None:
    assert gap_pct(101_000, 100_000) == pytest.approx(1.0)
    assert gap_pct(0, 100_000) is None  # IEP 0 = no equilibrium
    assert [gap_in_band(g) for g in (0.74, 0.75, 2.5, 2.6, 3.1, -1.2, None)] == [
        False, True, True, False, False, True, False,
    ]  # fmt: skip
    assert sector_agrees(1.2, 0.7)
    assert not sector_agrees(1.2, 0.5)
    assert not sector_agrees(1.2, -0.9)
    assert sector_agrees(-1.0, -0.6)


def test_poir_variants() -> None:
    assert poir(600, 400) == pytest.approx(0.2)
    assert poir(None, None, imbalance_qty=-300, equilibrium_qty=700) == pytest.approx(-0.3)
    assert poir(None, None) is None
    assert poir_contrary(-0.35, 1.5)
    assert not poir_contrary(-0.25, 1.5)
    assert not poir_contrary(0.4, 1.5)


def test_rs_beta_vwap_liquidity() -> None:
    index = [100 + i for i in range(61)]
    stock = [200 + 2 * i for i in range(61)]
    b = beta(
        [((y - x) / x) for x, y in itertools.pairwise(stock)],
        [((y - x) / x) for x, y in itertools.pairwise(index)],
    )
    assert b is not None
    assert 0.9 < b < 1.1
    assert excess_return_5d(stock, index, 1.0) == pytest.approx(10 / 310 - 5 / 155, abs=1e-12)
    assert vwap_nd([11] * 20, [9] * 20, [10] * 20, [100] * 20) == pytest.approx(10.0)
    assert median_traded_value([10] * 20, list(range(1, 21))) == pytest.approx(105.0)


def _day(volumes: list[int]) -> dict[int, int]:
    return dict(enumerate(volumes))


def test_rvol_rules() -> None:
    history = [_day([100] * 5)] * 18 + [None, None]  # 18 valid, 2 excluded (expiry/event)
    plain = rvol_window(_day([200, 100, 100, 50, 50]), history)
    assert (plain.value, plain.valid_days, plain.haircut) == (1.0, 18, False)
    heavy = rvol_window(_day([600, 100, 100, 100, 100]), history)  # first minute 60 %
    assert heavy.haircut
    assert heavy.value == pytest.approx(2.0 * 0.90)
    thin = rvol_window(_day([100] * 5), [_day([100] * 5)] * 14)
    assert thin.value is None
    assert thin.valid_days == 14
    gappy = [_day([100] * 5)] * 16 + [{0: 1, 1: 1, 2: 1, 3: 1}] * 4  # minute 4 missing
    assert rvol_window(_day([100] * 5), gappy).valid_days == 16  # missing != zero
    assert rvol_window({0: 100, 1: 100}, history).value is None  # today incomplete


def test_stage_b_candle_rules() -> None:
    bars_ = [Candle(100, 101, 99.5, 100.5, 1000), Candle(100.5, 102, 100.4, 101.8, 2000)]
    candle = merge_candles(bars_)
    assert (candle.open, candle.high, candle.low, candle.close, candle.volume) == (
        100,
        102,
        99.5,
        101.8,
        3000,
    )
    vwap = session_vwap(bars_)
    assert vwap is not None
    assert vwap < candle.close
    assert first_candle_side(candle, vwap) == 1  # CLV 0.92 and above VWAP
    assert first_candle_side(Candle(100, 102, 99.5, 101.0), vwap) == 0  # CLV 0.6
    assert first_candle_side(Candle(100, 101, 98, 98.2), 99.5) == -1
    assert range_fit(candle, 8.0) == pytest.approx(2.5 / 8.0)
    assert orrs(Candle(100, 102, 99, 101), Candle(200, 201, 199, 201)) == pytest.approx(0.005)


def test_regime_rule() -> None:
    assert regime_allows(1, 24_000, 24_500, 18.0)  # calm VIX: anything goes
    assert not regime_allows(1, 24_000, 24_500, 22.0)  # stress, below SMA: no longs
    assert regime_allows(-1, 24_000, 24_500, 22.0)
    assert not regime_allows(-1, 25_000, 24_500, 22.0)


def test_pct_ranks_and_composite() -> None:
    assert pct_ranks({"a": 1.0, "b": 2.0, "c": 2.0, "d": None}) == {
        "a": 1 / 3,
        "b": 2.5 / 3,
        "c": 2.5 / 3,
    }
    scored = composite(
        {"AAA": {"x": 3.0, "y": None}, "BBB": {"x": 1.0, "y": 5.0}, "CCC": {"x": 2.0, "y": 1.0}},
        {"x": 0.75, "y": 0.25},
    )
    by = {s.symbol: s for s in scored}
    assert by["AAA"].score == pytest.approx(100.0)  # y missing -> x weight renormalised to 1
    assert by["BBB"].score == pytest.approx(100 * (0.75 / 3 + 0.25 * 1.0))
    assert sum(by["BBB"].contributions.values()) == pytest.approx(by["BBB"].score)
    assert next(s.symbol for s in scored) == "AAA"
    tie = composite({"ZZZ": {"x": 1.0}, "AAA": {"x": 1.0}}, {"x": 1.0})
    assert [s.symbol for s in tie] == ["AAA", "ZZZ"]  # ties broken by symbol
