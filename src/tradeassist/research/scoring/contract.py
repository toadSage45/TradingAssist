"""Prompt, output schema and guardrails for Tier 2 (R1 §8, adopted).

The JSON schema goes to each provider's native structured-output parameter, never into the
prompt text. Filings are wrapped in ``<filing id="...">`` tags; the model may only cite
those ids. The LLM never does maths and never sees account data.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class CatalystDirection(StrEnum):
    STRONG_BULLISH = "STRONG_BULLISH"
    MILD_BULLISH = "MILD_BULLISH"
    NEUTRAL = "NEUTRAL"
    MILD_BEARISH = "MILD_BEARISH"
    STRONG_BEARISH = "STRONG_BEARISH"
    TOXIC_NO_TRADE = "TOXIC_NO_TRADE"


class CatalystScore(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    catalyst_direction: CatalystDirection
    catalyst_confidence: float = Field(ge=0.0, le=1.0)
    event_risk_veto: bool
    cited_filing_ids: list[str]
    summary_rationale: str = Field(max_length=280)


OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "catalyst_direction",
        "catalyst_confidence",
        "event_risk_veto",
        "cited_filing_ids",
        "summary_rationale",
    ],
    "properties": {
        "catalyst_direction": {"type": "string", "enum": [d.value for d in CatalystDirection]},
        "catalyst_confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "event_risk_veto": {"type": "boolean"},
        "cited_filing_ids": {"type": "array", "items": {"type": "string"}},
        "summary_rationale": {"type": "string", "maxLength": 280},
    },
}

SYSTEM_PROMPT = """You are a strict NSE India corporate-filing catalyst classifier for intraday equities.
Rules:
1. Use ONLY facts explicitly stated in the <filing id="..."> blocks. Never invent numbers, dates, or external context. Never perform math.
2. Output strictly valid JSON matching the provided schema.
3. Rubric:
  - TOXIC_NO_TRADE (event_risk_veto=true): SEBI enforcement/raid, auditor/CFO abrupt resignation, default/insolvency, trading halt, major plant disaster, unquantifiable governance shock. Overrides any bullish filing.
  - STRONG_BULLISH / STRONG_BEARISH: Material earnings/margin shock, large contract win/loss, accretive/dilutive M&A/demerger, major regulatory approval/ban.
  - MILD_BULLISH / MILD_BEARISH: Incremental capex, minor contract, routine rating shift.
  - NEUTRAL: Clerical/routine notices (analyst meet, share cert loss, trading window, ESOP) or insufficient facts.
4. Confidence: 0.0-0.3 ambiguous/conflicting, 0.4-0.6 moderate, 0.7-0.85 clear material catalyst, 0.9-1.0 unambiguous headline shock.
5. Multi-filing conflict: TOXIC_NO_TRADE wins; otherwise weigh the most material filing, reduce confidence by 0.25, and cite all relevant filing IDs.
6. cited_filing_ids MUST contain only exact IDs from the input tags (empty only if NEUTRAL). summary_rationale <= 280 chars.

Examples:
- Input: <filing id="F1">Resignation of Statutory Auditor M/s ABC effective immediately citing lack of info.</filing>
  Output: {"catalyst_direction":"TOXIC_NO_TRADE","catalyst_confidence":0.95,"event_risk_veto":true,"cited_filing_ids":["F1"],"summary_rationale":"Immediate statutory auditor resignation citing lack of information creates severe governance and halt risk."}
- Input: <filing id="F2">Intimation of Schedule of Analyst/Institutional Investor Meet on Dec 2.</filing>
  Output: {"catalyst_direction":"NEUTRAL","catalyst_confidence":0.90,"event_risk_veto":false,"cited_filing_ids":["F2"],"summary_rationale":"Routine investor meeting intimation with no material financial disclosure."}
- Input: <filing id="F3">Award of Rs 1,850 crore turnkey transmission order from PGCIL executable in 24 months.</filing>
  Output: {"catalyst_direction":"STRONG_BULLISH","catalyst_confidence":0.80,"event_risk_veto":false,"cited_filing_ids":["F3"],"summary_rationale":"Large Rs 1,850 Cr PGCIL transmission order provides strong multi-year revenue visibility."}"""  # noqa: E501


@dataclass(frozen=True, slots=True)
class FilingInput:
    filing_id: str
    text: str


MAX_FILING_CHARS = 2_500


def build_user_prompt(symbol: str, filings: Sequence[FilingInput]) -> str:
    blocks = [
        f'<filing id="{f.filing_id}">{" ".join(f.text.split())[:MAX_FILING_CHARS]}</filing>'
        for f in filings
    ]
    return f"Symbol: {symbol}\n" + "\n".join(blocks)


_MONEY_OR_PCT = re.compile(r"(?:₹|\brs\.?|\binr)\s*[\d,]+(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s*%", re.I)


def _norm_number(text: str) -> str:
    digits = re.sub(r"[^\d.%]", "", text)
    return digits.rstrip(".")


class GuardrailError(ValueError):
    pass


def validate_reply(raw: str, filings: Sequence[FilingInput]) -> CatalystScore:
    """Parse and check one reply; raises GuardrailError with a message the retry can quote."""
    try:
        score = CatalystScore.model_validate_json(raw)
    except ValidationError as exc:
        raise GuardrailError(f"schema: {exc.errors()[0]['msg']}") from exc
    ids = {f.filing_id for f in filings}
    cited = set(score.cited_filing_ids)
    if not cited <= ids:
        raise GuardrailError(f"cited unknown filing ids {sorted(cited - ids)}")
    if score.catalyst_direction is not CatalystDirection.NEUTRAL and not cited:
        raise GuardrailError("non-NEUTRAL verdict must cite at least one filing id")
    source = " ".join(f.text for f in filings)
    known = {_norm_number(m) for m in _MONEY_OR_PCT.findall(source)}
    for figure in _MONEY_OR_PCT.findall(score.summary_rationale):
        if _norm_number(figure) not in known:
            raise GuardrailError(f"rationale figure {figure!r} is not in the filings")
    if score.catalyst_direction is CatalystDirection.TOXIC_NO_TRADE and not score.event_risk_veto:
        score = score.model_copy(update={"event_risk_veto": True})
    return score
