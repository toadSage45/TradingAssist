from __future__ import annotations

import pytest

from tradeassist.domain.tier0 import (
    Action,
    Category,
    VetoInputs,
    VetoReason,
    classify_filing,
    evaluate_hard_vetoes,
)

# (subject, description, expected category, expected action) - mostly real 2026-11-28 items
KMP, REG, INS = Category.KMP_RESIGNATION, Category.REGULATORY_ACTION, Category.INSOLVENCY_DISASTER
VETO, BIAS, IGNORE = Action.VETO, Action.BIAS, Action.IGNORE
CASES = [
    ("Resignation", "Heritage Foods Limited has informed the Exchange regarding Resignation"
     " of Mr Srideep Madhavan Nair Kesavan as Chief Executive Officer", KMP, VETO),
    (None, "Please find attached details with respect to resignation of Chief Financial"
     " Officer.", KMP, VETO),
    ("Resignation of Director/KMP/SMP", "L&T Finance Limited has informed the Exchange"
     " about Resignation of Director/KMP/SMP", KMP, BIAS),
    ("Cessation", "regarding Cessation of Mr. Jinesh Shah as Chief Executive Urban Finance",
     KMP, BIAS),
    ("General Updates", "COMPLIANCE OF REGULATION 30 & 51 OF SEBI (LODR) REGULATIONS, 2015"
     " - DISCLOSURE OF IMPOSITION OF FINES OR PENALTY - reg", REG, BIAS),
    (None, "Receipt of warning letter from USFDA for the Halol facility", REG, VETO),
    (None, "Income Tax Department conducted search operations at the offices", REG, VETO),
    (None, "Intimation of order passed by the Hon'ble NCLT extending the re-initiated CIRP"
     " period", INS, VETO),
    (None, "Intimation regarding major fire at the Company's Dahej plant", INS, VETO),
    (None, "Corrigendum to the Intimation -Qualified Institutions Placement (QIP)",
     Category.RESTRUCTURING, VETO),
    (None, "Disclosure regarding invocation of pledge of promoter shares", Category.PLEDGE,
     VETO),
    (None, "ICRA has downgraded the long-term rating to [ICRA]D (default)",
     Category.CREDIT_RATING, VETO),
    (None, "CRISIL has reaffirmed the rating of the Company's bank facilities",
     Category.CREDIT_RATING, IGNORE),
    ("Outcome of Board Meeting", "Khfm Hospitality has submitted to the Exchange, the"
     " financial results for the period ended September 30, 2026.", Category.RESULTS, VETO),
    ("Awarding of order(s)/contract(s)", "Seamec Limited has informed the Exchange about"
     " Letter of Award", Category.ORDER_WIN, BIAS),
    ("Spurt in Volume", "Significant increase in volume has been observed. The Exchange, in"
     " order to ensure that investors have latest relevant information", Category.ROUTINE,
     IGNORE),
    ("Copy of Newspaper Publication", "newspaper publication of financial results",
     Category.ROUTINE, IGNORE),
    ("Board Meeting Intimation", "Board Meeting to be held on 15-Dec-2026 to consider results",
     Category.BOARD_MEETING_INTIMATION, IGNORE),
    ("Shareholders meeting", "copy Srutinizers report of Extraordinary General Meeting",
     Category.ROUTINE, IGNORE),
]  # fmt: skip


@pytest.mark.parametrize(("subject", "description", "category", "action"), CASES)
def test_classify_filing(
    subject: str | None, description: str, category: Category, action: Action
) -> None:
    verdict = classify_filing(subject, description)
    assert (verdict.category, verdict.action) == (category, action), verdict.matched


def test_hard_veto_found_in_pdf_text_beats_routine_subject() -> None:
    verdict = classify_filing(
        "Analysts/Institutional Investor Meet/Con. Call Updates",
        "Investor presentation",
        extracted_text="We note the resignation of our Statutory Auditors with effect from today.",
    )
    assert verdict.veto_reason is VetoReason.GOVERNANCE_SHOCK


def test_tentative_order_win_is_flagged() -> None:
    verdict = classify_filing(
        None, "Company emerged as L1 bidder for a proposed work order of Rs 450 cr"
    )
    assert (verdict.category, verdict.tentative, verdict.escalate) == (
        Category.ORDER_WIN,
        True,
        True,
    )


def test_unknown_filing_is_escalated() -> None:
    verdict = classify_filing("General Updates", "Update on business operations")
    assert (verdict.category, verdict.escalate) == (Category.UNCLASSIFIED, True)


def test_veto_aggregator() -> None:
    clean = evaluate_hard_vetoes(VetoInputs(in_ban_list=False, results_or_fundraise_today=False))
    assert not clean.veto
    resign = classify_filing(None, "resignation of Chief Financial Officer")
    decision = evaluate_hard_vetoes(
        VetoInputs(
            in_ban_list=True,
            results_or_fundraise_today=True,
            filing_verdicts=[resign, resign],
            surveillance="ST-ASM Stage 1",
            ex_date_veto=True,
            preopen_gap_pct=-6.5,
            ban_list_fresh=False,
            flagged_by_gap_news=True,
        )
    )
    assert decision.reasons == (
        VetoReason.FO_BAN,
        VetoReason.RESULTS_OR_FUNDRAISE_TODAY,
        VetoReason.GOVERNANCE_SHOCK,
        VetoReason.SURVEILLANCE,
        VetoReason.EX_DATE,
        VetoReason.PREOPEN_EXTREME,
        VetoReason.STALE_FEED,
        VetoReason.CALENDAR_GAP_NEWS,
    )


@pytest.mark.parametrize(
    ("gap", "qty", "veto"), [(5.9, 100, False), (6.1, 100, True), (0.5, 0, True)]
)
def test_preopen_veto(gap: float, qty: int, veto: bool) -> None:
    inputs = VetoInputs(False, False, preopen_gap_pct=gap, preopen_final_quantity=qty)
    assert evaluate_hard_vetoes(inputs).veto is veto
