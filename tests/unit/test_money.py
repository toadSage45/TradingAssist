from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tradeassist.config.market_rules import MarketRulesRegistry
from tradeassist.domain.money import (
    BrokerageSchedule,
    Rounding,
    Side,
    equity_intraday_charges,
    format_inr,
    marketable_limit,
    paise,
    round_to_tick,
)

ZERODHA_INTRADAY = BrokerageSchedule(rate=Decimal("0.0003"), cap_paise=2000)


def test_paise_conversion_is_exact() -> None:
    assert paise("400") == 40_000
    assert paise("0.05") == 5
    assert paise(Decimal("1234.56")) == 123_456
    with pytest.raises(ValueError, match="sub-paisa"):
        paise("0.005")


def test_format_inr() -> None:
    assert format_inr(20_062) == "₹200.62"
    assert format_inr(-150) == "-₹1.50"


def test_zerodha_calculator_golden(market_rules: MarketRulesRegistry) -> None:
    """0A/0B golden: buy 1,000 @ ₹400, sell 1,000 @ ₹440 -> ₹200.62 total."""
    fees = market_rules.for_date(date(2026, 11, 27)).equity_intraday
    charges = equity_intraday_charges(
        buy_turnover=paise("400000"),
        sell_turnover=paise("440000"),
        fees=fees,
        brokerage=ZERODHA_INTRADAY,
    )
    assert charges.brokerage == 4_000
    assert charges.stt == 11_000
    assert charges.exchange_txn == 2_579
    assert charges.sebi_fee == 84
    assert charges.stamp == 1_200
    assert charges.gst == 1_199
    assert charges.total == 20_062


def test_small_trade_brokerage_not_capped(market_rules: MarketRulesRegistry) -> None:
    fees = market_rules.for_date(date(2026, 11, 27)).equity_intraday
    charges = equity_intraday_charges(paise("10000"), paise("10000"), fees, ZERODHA_INTRADAY)
    assert charges.brokerage == 600  # 0.03% of ₹10,000 = ₹3 per leg


@pytest.mark.parametrize(
    ("price", "tick", "mode", "expected"),
    [
        (40_003, 5, Rounding.DOWN, 40_000),
        (40_003, 5, Rounding.UP, 40_005),
        (40_002, 5, Rounding.NEAREST, 40_000),
        (40_003, 5, Rounding.NEAREST, 40_005),
        (40_005, 5, Rounding.UP, 40_005),
    ],
)
def test_round_to_tick(price: int, tick: int, mode: Rounding, expected: int) -> None:
    assert round_to_tick(price, tick, mode) == expected


@given(
    price=st.integers(min_value=0, max_value=10_000_000),
    tick=st.sampled_from([1, 5, 10, 50, 100, 500]),
    mode=st.sampled_from(list(Rounding)),
)
def test_round_to_tick_is_aligned_and_directional(price: int, tick: int, mode: Rounding) -> None:
    rounded = round_to_tick(price, tick, mode)
    assert rounded % tick == 0
    assert abs(rounded - price) < tick
    if mode is Rounding.DOWN:
        assert rounded <= price
    if mode is Rounding.UP:
        assert rounded >= price


@given(
    ref=st.integers(min_value=1_000, max_value=5_000_000),
    bps=st.integers(min_value=0, max_value=100),
    tick=st.sampled_from([1, 5, 10]),
)
def test_marketable_limit_crosses_reference(ref: int, bps: int, tick: int) -> None:
    buy = marketable_limit(ref, bps, tick, Side.BUY)
    sell = marketable_limit(ref, bps, tick, Side.SELL)
    assert buy % tick == 0
    assert sell % tick == 0
    assert buy >= ref
    assert sell <= ref


def test_invalid_inputs_rejected(market_rules: MarketRulesRegistry) -> None:
    fees = market_rules.for_date(date(2026, 11, 27)).equity_intraday
    with pytest.raises(ValueError, match="tick"):
        round_to_tick(100, 0, Rounding.DOWN)
    with pytest.raises(ValueError, match="price"):
        round_to_tick(-1, 5, Rounding.DOWN)
    with pytest.raises(ValueError, match="buffer"):
        marketable_limit(100, -1, 5, Side.BUY)
    with pytest.raises(ValueError, match="turnover"):
        equity_intraday_charges(-1, 0, fees, ZERODHA_INTRADAY)
