"""Catalyst scorecard and run manifest: the research -> execution contract (Phase 1.6).

Both nodes validate this schema; the execution engine refuses anything it cannot parse.
``final_veto`` = Tier 0 hard vetoes OR the LLM's ``event_risk_veto``.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1
DEGRADED_HALT_FRACTION = 0.25


class ScoreStatus(StrEnum):
    OK = "OK"
    DEGRADED_RULE_ONLY = "DEGRADED_RULE_ONLY"  # Tier 0 only (no LLM needed or available)
    DEGRADED_NEUTRAL = "DEGRADED_NEUTRAL"  # deadline / all backends failed


class ScoreSource(StrEnum):
    DETERMINISTIC = "DETERMINISTIC"
    LLM_VERIFIED = "LLM_VERIFIED"
    FALLBACK_NEUTRAL = "FALLBACK_NEUTRAL"


class OverallHealth(StrEnum):
    GREEN = "GREEN"
    PARTIAL = "PARTIAL"
    HALT = "HALT"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Scorecard(_Frozen):
    schema_version: int = SCHEMA_VERSION
    trade_date: date
    symbol: str
    isin: str
    catalyst_direction: str = "NEUTRAL"
    catalyst_confidence: float = Field(0.0, ge=0.0, le=1.0)
    final_veto: bool = False
    veto_reasons: tuple[str, ...] = ()
    fii_participant_regime: str = "NEUTRAL"
    regime_mode: str = "INSUFFICIENT_HISTORY"
    status: ScoreStatus = ScoreStatus.DEGRADED_RULE_ONLY
    score_source: ScoreSource = ScoreSource.DETERMINISTIC
    completeness: float = Field(1.0, ge=0.0, le=1.0)
    data_freshness_ok: bool = True
    calendar_state: str = "KNOWN"
    size_multiplier: float = Field(1.0, ge=0.0, le=1.0)  # 0.5 when calendar_state UNKNOWN
    filing_category: str | None = None
    preopen_gap_pct: float | None = None
    preopen_imbalance_ratio: float | None = None
    missing_inputs: tuple[str, ...] = ()
    cited_filing_ids: tuple[str, ...] = ()
    summary_rationale: str = ""


class RunManifest(_Frozen):
    schema_version: int = SCHEMA_VERSION
    trade_date: date
    run_id: str
    completed_at: datetime
    universe_size: int
    degraded_count: int
    overall_health: OverallHealth
    halt_reasons: tuple[str, ...] = ()
    stage: str = "SCORED"  # SCORED -> PREOPEN_MERGED


def overall_health(
    cards: list[Scorecard], core_feeds_ok: bool, extra_halt_reasons: tuple[str, ...] = ()
) -> tuple[OverallHealth, tuple[str, ...]]:
    reasons = list(extra_halt_reasons)
    if not core_feeds_ok:
        reasons.append("CORE_FEED_MISSING")
    degraded = sum(1 for c in cards if c.status is ScoreStatus.DEGRADED_NEUTRAL)
    if cards and degraded / len(cards) > DEGRADED_HALT_FRACTION:
        reasons.append(f"DEGRADED_OVER_25PCT ({degraded}/{len(cards)})")
    if not cards:
        reasons.append("EMPTY_UNIVERSE")
    if reasons:
        return OverallHealth.HALT, tuple(reasons)
    return (OverallHealth.PARTIAL if degraded else OverallHealth.GREEN), ()
