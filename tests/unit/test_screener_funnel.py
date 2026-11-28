from __future__ import annotations

import random

from tradeassist.domain.screener.factors import Candle
from tradeassist.domain.screener.funnel import (
    MarketContext,
    OpeningData,
    PreOpen,
    SymbolState,
    sector_gaps,
    stage_a,
    stage_b,
)

HISTORY = tuple({m: 1000 for m in range(5)} for _ in range(20))


def state(symbol: str, sector: str, **over: object) -> SymbolState:
    base: dict[str, object] = dict(
        symbol=symbol, isin=f"INE{symbol:0>9}"[:12], sector=sector, prev_close=100_000,
        atr14=2_500.0, atr14_pct=2.5, median_traded_value=1e11, compressed=False,
        cpr_width_pct=0.5, clv_prev=0.6, rs_5d=0.0, above_vwap20=True, rvol_history=HISTORY,
    )  # fmt: skip
    base.update(over)
    return SymbolState(**base)  # type: ignore[arg-type]


def pre(gap_pct: float, **over: object) -> PreOpen:
    base: dict[str, object] = dict(
        iep=round(100_000 * (1 + gap_pct / 100)), buy_qty=600, sell_qty=400
    )
    base.update(over)
    return PreOpen(**base)  # type: ignore[arg-type]


STATES = [
    state("BANKA", "BANK"), state("BANKB", "BANK"), state("BANKC", "BANK", compressed=True),
    state("ITA", "IT"), state("ITB", "IT"), state("ITC", "IT"),
    state("CHEAP", "IT", prev_close=9_000),
    state("SLEEPY", "BANK", atr14_pct=1.2),
]  # fmt: skip
PREOPEN = {
    "BANKA": pre(1.5), "BANKB": pre(1.2), "BANKC": pre(1.0, buy_qty=300, sell_qty=700),
    "ITA": pre(-1.8, buy_qty=400, sell_qty=600), "ITB": pre(-1.4, buy_qty=400, sell_qty=600),
    "ITC": pre(-3.5), "CHEAP": pre(-1.5), "SLEEPY": pre(1.4),
}  # fmt: skip


def test_sector_gap_median() -> None:
    gaps = {"A": 1.0, "B": 2.0, "C": 3.0, "D": -1.0, "E": None}
    assert sector_gaps(gaps, {"A": "X", "B": "X", "C": "X", "D": "Y", "E": "Y"}) == {"X": 2.0}


def test_stage_a_filters_and_reasons() -> None:
    result = stage_a(STATES, PREOPEN, exclusions={"BANKB": ("FO_BAN",)})
    assert result.rejected["BANKB"] == ("EXCLUDED:FO_BAN",)
    assert "PRICE_BELOW_100" in result.rejected["CHEAP"]
    assert "ATR_PCT_LOW" in result.rejected["SLEEPY"]
    assert "GAP_OUT_OF_BAND" in result.rejected["ITC"]  # -3.5 %
    assert "POIR_CONTRARY" in result.rejected["BANKC"]  # gap up, sellers 70 %
    assert set(result.symbols) == {"BANKA", "ITA", "ITB"}
    by = {c.symbol: c for c in result.candidates}
    assert (by["BANKA"].side, by["ITA"].side) == (1, -1)
    assert set(result.symbols) | set(result.rejected) == {s.symbol for s in STATES}


def test_stage_a_is_deterministic_and_never_pads() -> None:
    shuffled = STATES[:]
    random.Random(4).shuffle(shuffled)
    a1 = stage_a(STATES, PREOPEN, {})
    a2 = stage_a(shuffled, dict(reversed(list(PREOPEN.items()))), {})
    assert a1.symbols == a2.symbols
    assert [round(c.score, 9) for c in a1.candidates] == [round(c.score, 9) for c in a2.candidates]
    assert len(stage_a(STATES, PREOPEN, {}, top=2).candidates) == 2
    assert stage_a(STATES, {}, {}).candidates == []  # no pre-open -> nobody, not a relaxed list


def test_near_circuit_exclusion() -> None:
    near = {**PREOPEN, "BANKA": pre(1.5, upper_band=102_500)}  # IEP 101,500 is within 2 %
    assert "NEAR_CIRCUIT" in stage_a(STATES, near, {}).rejected["BANKA"]


def _bars(o: float, closes: list[float], vol: int = 4000, spread: float = 0.2) -> list[Candle]:
    out, prev = [], o
    for c in closes:
        out.append(Candle(prev, max(prev, c) + spread, min(prev, c) - spread, c, vol))
        prev = c
    return out


def _opening(bars: list[Candle], bias: float = 0.0) -> OpeningData:
    return OpeningData(bars, {m: b.volume for m, b in enumerate(bars)}, bias)


MARKET = MarketContext(
    {"BANK": Candle(500, 501, 499.5, 500.5), "IT": Candle(300, 300.2, 298.5, 298.8)},
    nifty_close=24_600,
    nifty_sma20=24_500,
    vix=15.0,
)


def test_stage_b_rules() -> None:
    a = stage_a(STATES, PREOPEN, {})
    by_state = {s.symbol: s for s in STATES}
    # BANKA: strong up candle, range 1,000 paise vs ATR 2,500 -> fit 0.40, RVOL 4.0
    up = _bars(101_500, [101_800, 102_000, 102_200, 102_350, 102_450], spread=10)
    # ITA: down candle that closes mid-range -> direction rule fails (C1)
    chop = _bars(98_200, [97_900, 97_700, 97_800, 98_000, 97_950], spread=10)
    # ITB: clean down candle but the catalyst is bullish -> rejected
    down = _bars(98_600, [98_400, 98_200, 98_000, 97_800, 97_650], spread=10)
    opening = {"BANKA": _opening(up), "ITA": _opening(chop), "ITB": _opening(down, bias=0.6)}
    b = stage_b(a, by_state, opening, MARKET)
    assert b.symbols == ["BANKA"]
    assert "DIRECTION_DISAGREES" in b.rejected["ITA"]
    assert "CATALYST_OPPOSES" in b.rejected["ITB"]
    assert set(b.symbols) <= set(a.symbols)


def test_stage_b_regime_and_rvol() -> None:
    a = stage_a(STATES, PREOPEN, {})
    by_state = {s.symbol: s for s in STATES}
    up = _bars(101_500, [101_800, 102_000, 102_200, 102_350, 102_450], spread=10)
    stressed = MarketContext(
        MARKET.sector_candles, nifty_close=24_000, nifty_sma20=24_500, vix=23.0
    )
    assert (
        "REGIME_BLOCKS_SIDE"
        in stage_b(a, by_state, {"BANKA": _opening(up)}, stressed).rejected["BANKA"]
    )
    quiet = [Candle(b.open, b.high, b.low, b.close, 1000) for b in up]  # RVOL 1.0
    assert "RVOL_LOW" in stage_b(a, by_state, {"BANKA": _opening(quiet)}, MARKET).rejected["BANKA"]
