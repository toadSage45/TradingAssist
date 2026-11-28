"""Live screener glue (execution node): pre-open quotes + catalyst scorecards -> funnel.

* Stage A exclusions: every catalyst ``final_veto`` reason (ban, results day, governance
  shock, ...) and a missing scorecard (fail closed);
* Stage B catalyst bias: +confidence for bullish, -confidence for bearish, 0 for neutral.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from tradeassist.domain.preopen import PreOpenQuote
from tradeassist.domain.scorecard import Scorecard
from tradeassist.domain.screener.funnel import PreOpen, StageResult, SymbolState, stage_a

_DIRECTION = {
    "STRONG_BULLISH": 1.0, "MILD_BULLISH": 0.5, "NEUTRAL": 0.0, "MILD_BEARISH": -0.5,
    "STRONG_BEARISH": -1.0, "TOXIC_NO_TRADE": 0.0,
}  # fmt: skip


def preopen_inputs(
    states: Sequence[SymbolState], quotes: Mapping[str, PreOpenQuote]
) -> dict[str, PreOpen]:
    out = {}
    for st in states:
        q = quotes.get(f"NSE_EQ|{st.isin}")
        if q is None:
            continue
        out[st.symbol] = PreOpen(
            iep=q.iep_paise, buy_qty=q.total_buy_quantity, sell_qty=q.total_sell_quantity,
            imbalance_qty=q.imbalance_quantity, equilibrium_qty=q.final_quantity,
            lower_band=q.lower_circuit_paise, upper_band=q.upper_circuit_paise,
        )  # fmt: skip
    return out


def catalyst_exclusions(
    states: Sequence[SymbolState], cards: Mapping[str, Scorecard]
) -> dict[str, tuple[str, ...]]:
    out: dict[str, tuple[str, ...]] = {}
    for st in states:
        card = cards.get(st.symbol)
        if card is None:
            out[st.symbol] = ("NO_CATALYST_SCORECARD",)
        elif card.final_veto:
            out[st.symbol] = card.veto_reasons or ("CATALYST_VETO",)
    return out


def catalyst_bias(card: Scorecard | None) -> float:
    if card is None:
        return 0.0
    return _DIRECTION.get(card.catalyst_direction, 0.0) * card.catalyst_confidence


def run_stage_a(
    states: Sequence[SymbolState],
    quotes: Mapping[str, PreOpenQuote],
    cards: Mapping[str, Scorecard],
) -> StageResult:
    return stage_a(states, preopen_inputs(states, quotes), catalyst_exclusions(states, cards))
