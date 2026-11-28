from __future__ import annotations

from hypothesis import given, settings

from tests.strategies.ohlcv import Bar, bars


@settings(max_examples=200)
@given(bars(tick=5))
def test_generated_bars_respect_ohlc_invariants(series: list[Bar]) -> None:
    assert all(bar.is_valid(5) for bar in series)
    stamps = [bar.ts for bar in series]
    assert stamps == sorted(stamps)
    assert len(set(stamps)) == len(stamps)
    assert all(bar.ts.utcoffset() is not None for bar in series)


@given(bars(tick=1, min_bars=50, max_bars=50))
def test_freeze_bars_have_zero_range(series: list[Bar]) -> None:
    for bar in series:
        if bar.high == bar.low:
            assert bar.open == bar.close == bar.high
