"""Tier 0 deterministic filing triage and the hard-veto aggregator (Phase 1.4, R1 §6).

Order of evaluation for one filing:

1. **Hard-veto patterns** over *all* text we have (subject + description + any extracted
   PDF text), so bad news inside an innocuous-looking filing cannot slip through.
2. **Routine subjects** (newspaper ads, trading window, investor meets, ...) -> IGNORE.
   Matched on the subject only, after the veto scan.
3. **Directional / event categories** -> BIAS or VETO; ambiguous ones are escalated to the
   LLM tier with the category attached.
4. Anything else -> UNCLASSIFIED, escalated.

Results filings are treated as an **event-volatility veto** for the day (1A-bis: no
automated XBRL parsing); results/fund-raise meetings *scheduled* today come from the
derived calendar. Vetoes always win: ``final_veto = tier0_veto or llm.event_risk_veto``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum


class Category(StrEnum):
    KMP_RESIGNATION = "KMP_RESIGNATION"
    REGULATORY_ACTION = "REGULATORY_ACTION"
    INSOLVENCY_DISASTER = "INSOLVENCY_DISASTER"
    PLEDGE = "PLEDGE"
    CREDIT_RATING = "CREDIT_RATING"
    RESTRUCTURING = "RESTRUCTURING"  # merger / demerger / open offer / QIP
    TRADING_SUSPENSION = "TRADING_SUSPENSION"
    RESULTS = "RESULTS"
    ORDER_WIN = "ORDER_WIN"
    BULK_BLOCK = "BULK_BLOCK"
    FUND_RAISE_OR_ACQUISITION = "FUND_RAISE_OR_ACQUISITION"
    LITIGATION = "LITIGATION"
    BOARD_MEETING_INTIMATION = "BOARD_MEETING_INTIMATION"
    ROUTINE = "ROUTINE"
    UNCLASSIFIED = "UNCLASSIFIED"


class Action(StrEnum):
    VETO = "VETO"
    BIAS = "BIAS"  # directional candidate; strength/direction decided by Tier 1/2
    IGNORE = "IGNORE"


class VetoReason(StrEnum):
    FO_BAN = "FO_BAN"
    RESULTS_OR_FUNDRAISE_TODAY = "RESULTS_OR_FUNDRAISE_TODAY"
    RESULTS_RELEASED = "RESULTS_RELEASED"
    GOVERNANCE_SHOCK = "GOVERNANCE_SHOCK"
    REGULATORY_SHOCK = "REGULATORY_SHOCK"
    INSOLVENCY_DISASTER = "INSOLVENCY_DISASTER"
    PLEDGE_INVOCATION = "PLEDGE_INVOCATION"
    RATING_DEFAULT = "RATING_DEFAULT"
    CORPORATE_RESTRUCTURING = "CORPORATE_RESTRUCTURING"
    TRADING_SUSPENSION = "TRADING_SUSPENSION"
    SURVEILLANCE = "SURVEILLANCE"
    EX_DATE = "EX_DATE"
    PREOPEN_EXTREME = "PREOPEN_EXTREME"
    STALE_FEED = "STALE_FEED"
    CALENDAR_GAP_NEWS = "CALENDAR_GAP_NEWS"


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


_REGULATOR = (
    r"sebi|rbi|reserve bank|usfda|us fda|fda|cci|irdai|enforcement directorate|\bed\b|cbi"
    r"|income.?tax|gst|dgca|nclat"
)
_ADVERSE = (
    r"penalt\w*|search\w*|raid\w*|warning letter|form 483|483 observations?|import alert"
    r"|official action indicated|\boai\b|\bban(ned)?\b|show.?cause|debar\w*"
    r"|cancel\w* (of )?licen[cs]e|seiz\w*|(provisional )?attachment of (bank|assets?|propert\w*"
    r"|accounts?)"
)

# 1. Hard vetoes (any text). Order matters only for the reported category.
_HARD: tuple[tuple[re.Pattern[str], Category, VetoReason], ...] = (
    (
        _rx(
            # Only the roles R1 lists. The generic NSE subject "Resignation of
            # Director/KMP/SMP" and divisional heads go to the LLM tier instead.
            r"(resignation|resigned|cessation|ceased)\b.{0,80}\b(statutory auditors?"
            r"|chief executive officer|\bceo\b|chief financial officer|\bcfo\b"
            r"|managing director|\bmd\b|whole.?time director)"
            r"|(statutory auditors?|\bceo\b|\bcfo\b|managing director)\b.{0,40}"
            r"\b(resign\w*|cessation)"
        ),
        Category.KMP_RESIGNATION,
        VetoReason.GOVERNANCE_SHOCK,
    ),
    (
        _rx(
            rf"\b({_REGULATOR})\b.{{0,120}}\b({_ADVERSE})|\b({_ADVERSE}).{{0,80}}\b({_REGULATOR})\b"
        ),
        Category.REGULATORY_ACTION,
        VetoReason.REGULATORY_SHOCK,
    ),
    (
        _rx(
            r"insolvency|\bibc\b|corporate insolvency resolution|\bcirp\b"
            r"|nclt.{0,60}(admit|petition|application)|winding.?up|liquidat\w+|major fire"
            r"|fire (incident|accident|broke)"
            r"|explosion|plant shut.?down|shut.?down of (the )?(plant|unit|factory)|lock.?out"
            r"|(workers?|labour|employees?)'? strike|suspension of (operations|production)"
        ),
        Category.INSOLVENCY_DISASTER,
        VetoReason.INSOLVENCY_DISASTER,
    ),
    (
        _rx(r"invocation of (the )?pledge|pledge.{0,40}invoked"),
        Category.PLEDGE,
        VetoReason.PLEDGE_INVOCATION,
    ),
    (
        _rx(
            r"downgrad\w*.{0,80}(\bd\b|default|junk|sub.?investment)"
            r"|\b(default|d)\s*(rating|grade)\b|issuer not cooperating"
        ),
        Category.CREDIT_RATING,
        VetoReason.RATING_DEFAULT,
    ),
    (
        _rx(
            r"scheme of (amalgamation|arrangement|merger)|\bamalgamation\b|\bmerger\b|\bdemerger\b"
            r"|open offer|\bqip\b|qualified institutions? placement"
        ),
        Category.RESTRUCTURING,
        VetoReason.CORPORATE_RESTRUCTURING,
    ),
    (
        _rx(r"suspension of trading|trading (in the securities )?(is |has been )?suspended"),
        Category.TRADING_SUSPENSION,
        VetoReason.TRADING_SUSPENSION,
    ),
)

# 2. Routine subjects (subject line only).
_ROUTINE = _rx(
    r"trading window|newspaper|loss of share|duplicate share|analysts?.{0,30}meet"
    r"|investor.{0,20}meet"
    r"|con\.? ?call|earnings call|esop|esos|esps|transcript|audio recording|video recording"
    r"|voting results?|postal ballot|scrutini[sz]er|certificate under reg|reg(ulation)? 74|74\(5\)"
    r"|compliance certificate|shareholding pattern|change in (registrar|rta)|book closure"
    r"|record date|loss of certificate|issue of duplicate|shareholders meeting"
    r"|spurt in volume"
)

# 3. Directional / event categories.
_RESULTS = _rx(
    r"financial results?|quarterly results?|integrated filing.{0,20}financial"
    r"|unaudited.{0,40}results"
)
_INTIMATION = _rx(r"board meeting intimation|prior intimation|intimation of board meeting")
_ORDER_WIN = (  # never bare "order": "in order to", "orders passed" are not order wins
    r"(award\w*|receiv\w*|bagg\w*|secur\w*|won|win\w*)\b.{0,40}\b(orders?|contracts?)\b"
    r"|letter of (award|intent)|\bloa\b|\bloi\b|(work|purchase|export) orders?|empanel"
)
_RATING = r"credit rating|\bcrisil\b|\bicra\b|care ratings|india ratings|\bfitch\b|moody|\bs&p\b"
_FUNDING = (
    r"acquisition|acquire|preferential|rights issue|fund.?rais|allotment of (equity|warrants)"
)
_LITIGATION = r"litigation|arbitration|arbitral award|nclt|court|tribunal|demand notice|tax demand"
_DIRECTIONAL: tuple[tuple[re.Pattern[str], Category], ...] = (
    (_rx(_ORDER_WIN), Category.ORDER_WIN),
    (_rx(r"bulk deal|block deal"), Category.BULK_BLOCK),
    (_rx(_RATING), Category.CREDIT_RATING),
    (_rx(_FUNDING), Category.FUND_RAISE_OR_ACQUISITION),
    (_rx(r"pledge|encumbrance|sast.{0,20}31"), Category.PLEDGE),
    (_rx(_LITIGATION), Category.LITIGATION),
    (_rx(r"resignation|cessation"), Category.KMP_RESIGNATION),  # non-veto roles: escalate
    (_rx(r"penalt\w*|\bfines?\b|show.?cause|orders? passed"), Category.REGULATORY_ACTION),
)
_TENTATIVE = _rx(
    r"proposed|in.?principle|\bmou\b|memorandum of understanding|subject to|l1 bidder|lowest bidder"
)
_REAFFIRMED = _rx(r"reaffirm|re-affirm|withdrawn at the request")


@dataclass(frozen=True, slots=True)
class Tier0Verdict:
    category: Category
    action: Action
    veto_reason: VetoReason | None = None
    escalate: bool = False  # send to Tier 1/2 for direction/strength
    tentative: bool = False  # order win "proposed"/"MoU"/"L1": discount confidence
    matched: str = ""

    @property
    def veto(self) -> bool:
        return self.action is Action.VETO


def _norm(text: str) -> str:
    return " ".join(text.split())


# Citations of a regulation ("SEBI (LODR) Regulations, 2015") name the regulator without
# any action by it; drop them before the regulator scan.
_REGULATION_CITATION = _rx(
    r"\bsebi\s*\((lodr|listing obligations[^)]*|sast|pit|prohibition of insider[^)]*"
    r"|substantial acquisition[^)]*|icdr|issue of capital[^)]*|depositories[^)]*)\)"
    r"\s*(regulations?)?,?\s*(\d{4})?"
)


def classify_filing(
    subject: str | None, description: str, extracted_text: str = ""
) -> Tier0Verdict:
    subject = _norm(subject or "")
    everything = _norm(" ".join((subject, description, extracted_text)))
    scan = _REGULATION_CITATION.sub(" ", everything)
    for pattern, category, reason in _HARD:
        m = pattern.search(scan)
        if m:
            return Tier0Verdict(category, Action.VETO, reason, matched=m.group(0)[:120])
    if subject and _ROUTINE.search(subject):
        return Tier0Verdict(Category.ROUTINE, Action.IGNORE, matched=subject[:120])
    head = _norm(f"{subject} {description}")
    if _INTIMATION.search(head):
        return Tier0Verdict(Category.BOARD_MEETING_INTIMATION, Action.IGNORE)  # calendar handles it
    m = _RESULTS.search(head)
    if m:
        return Tier0Verdict(
            Category.RESULTS, Action.VETO, VetoReason.RESULTS_RELEASED, matched=m.group(0)
        )
    for pattern, category in _DIRECTIONAL:
        m = pattern.search(head)
        if not m:
            continue
        if category is Category.CREDIT_RATING and _REAFFIRMED.search(head):
            return Tier0Verdict(category, Action.IGNORE, matched=m.group(0))
        return Tier0Verdict(
            category,
            Action.BIAS,
            escalate=True,
            tentative=category is Category.ORDER_WIN and bool(_TENTATIVE.search(head)),
            matched=m.group(0),
        )
    return Tier0Verdict(Category.UNCLASSIFIED, Action.BIAS, escalate=True)


@dataclass(frozen=True, slots=True)
class VetoInputs:
    """Everything the deterministic hard-veto list needs for one symbol on one day."""

    in_ban_list: bool
    results_or_fundraise_today: bool
    filing_verdicts: Iterable[Tier0Verdict] = ()  # filings since the previous session
    surveillance: str | None = None
    ex_date_veto: bool = False
    preopen_gap_pct: float | None = None
    preopen_final_quantity: int | None = None
    ban_list_fresh: bool = True
    calendar_fresh: bool = True
    flagged_by_gap_news: bool = False


PREOPEN_GAP_LIMIT_PCT = 6.0


@dataclass(frozen=True, slots=True)
class VetoDecision:
    reasons: tuple[VetoReason, ...] = field(default_factory=tuple)

    @property
    def veto(self) -> bool:
        return bool(self.reasons)


def evaluate_hard_vetoes(inputs: VetoInputs) -> VetoDecision:
    reasons: list[VetoReason] = []
    if inputs.in_ban_list:
        reasons.append(VetoReason.FO_BAN)
    if inputs.results_or_fundraise_today:
        reasons.append(VetoReason.RESULTS_OR_FUNDRAISE_TODAY)
    for verdict in inputs.filing_verdicts:
        if verdict.veto_reason is not None and verdict.veto_reason not in reasons:
            reasons.append(verdict.veto_reason)
    if inputs.surveillance:
        reasons.append(VetoReason.SURVEILLANCE)
    if inputs.ex_date_veto:
        reasons.append(VetoReason.EX_DATE)
    gap = inputs.preopen_gap_pct
    if (gap is not None and abs(gap) > PREOPEN_GAP_LIMIT_PCT) or inputs.preopen_final_quantity == 0:
        reasons.append(VetoReason.PREOPEN_EXTREME)
    if not (inputs.ban_list_fresh and inputs.calendar_fresh):
        reasons.append(VetoReason.STALE_FEED)
    if inputs.flagged_by_gap_news:
        reasons.append(VetoReason.CALENDAR_GAP_NEWS)
    return VetoDecision(tuple(reasons))
