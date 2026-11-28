from __future__ import annotations

from datetime import date, datetime

import pytest

from tradeassist.core.clock import IST
from tradeassist.domain.corporate_calendar import (
    ActionKind,
    BoardMeetingCalendar,
    MeetingKind,
    classify_action,
    classify_purpose,
    dividend_paise,
    ex_date_veto,
    extract_meeting_date,
    find_dates,
    intimation_from_item,
)

ANNOUNCED = date(2026, 11, 28)


def _at(day: int, month: int = 11, hour: int = 10) -> datetime:
    return datetime(2026, month, day, hour, 0, tzinfo=IST)


def test_find_dates_formats() -> None:
    text = "15-Dec-2026, 07/12/2026, 28th November, 2026, December 15, 2026 and 5 Jan 2027"
    assert [f.value for f in find_dates(text)] == [
        date(2026, 12, 15),
        date(2026, 12, 7),
        date(2026, 11, 28),
        date(2026, 12, 15),
        date(2027, 1, 5),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Mono Pharmacare Limited has informed the Exchange about Board Meeting to be held on"
            " 15-Dec-2026 to inter-alia consider and approve the Unaudited Financial results of the"
            " Company for the Half Yearly ended September 2026",
            date(2026, 12, 15),
        ),
        (
            "the meeting of the Board of Directors of the Company is scheduled on 07/12/2026 ,inter"
            " alia, to consider",
            date(2026, 12, 7),
        ),
        # quarter-end date first, meeting date second: the period date must be skipped
        (
            "results for the quarter ended 31st December 2026 at the meeting to be held on"
            " Monday, 9th February, 2027",
            date(2027, 2, 9),
        ),
        ("for the half year ended 30th September 2026", None),
        # two un-cued future dates: ambiguous, refuse to guess
        ("consider 10-Dec-2026 or 12-Dec-2026", None),
    ],
)
def test_extract_meeting_date(text: str, expected: date | None) -> None:
    assert extract_meeting_date(text, ANNOUNCED) == expected


def test_classify_purpose() -> None:
    assert classify_purpose("Audited Results;General;Quarterly Results") == {MeetingKind.RESULTS}
    assert classify_purpose(
        "Increase in Authorised Capital;General;Preferential Issue of shares"
    ) == {MeetingKind.FUNDRAISE}
    assert classify_purpose("General") == {MeetingKind.OTHER}


def test_intimation_filters() -> None:
    common = {
        "isin": "INE000000001",
        "purpose": None,
        "published_at": _at(28),
        "first_seen_at": _at(28),
    }
    outcome = intimation_from_item(
        source="BSE_ANN",
        subject=None,
        description="Submission of Outcome of Board meeting held on 28th November, 2026 for NCDs",
        meeting_date=None,
        **common,  # type: ignore[arg-type]
    )
    assert outcome is None
    intimation = intimation_from_item(
        source="NSE_ANN",
        subject="Board Meeting Intimation",
        description="Board Meeting to be held on 15-Dec-2026 to consider the Unaudited results",
        meeting_date=None,
        **common,  # type: ignore[arg-type]
    )
    assert intimation is not None
    assert intimation.meeting_date == date(2026, 12, 15)
    assert intimation.kinds == {MeetingKind.RESULTS}
    unresolved = intimation_from_item(
        isin=None, source="NSE_BM", subject=None, description="x", purpose=None,
        meeting_date=date(2026, 12, 1), published_at=None, first_seen_at=_at(28),
    )  # fmt: skip
    assert unresolved is None


def _bm(isin: str, meeting: date, purpose: str, announced: datetime) -> object:
    return intimation_from_item(
        isin=isin, source="NSE_BM", subject=None, description=purpose, purpose=None,
        meeting_date=meeting, published_at=announced, first_seen_at=announced,
    )  # fmt: skip


def test_postponement_overwrites_and_other_meetings_coexist() -> None:
    items = [
        _bm("INE1", date(2026, 11, 28), "To consider financial results", _at(20)),
        _bm("INE1", date(2026, 12, 15), "re-scheduled; to consider financial results", _at(28)),
        _bm("INE1", date(2026, 11, 30), "Other business matters", _at(25)),
        _bm("INE2", date(2026, 12, 15), "Preferential issue of warrants", _at(26)),
    ]
    cal = BoardMeetingCalendar([i for i in items if i is not None])  # type: ignore[misc]
    assert not cal.has_results_or_fundraise("INE1", date(2026, 11, 28))  # postponed away
    assert cal.kinds_on("INE1", date(2026, 12, 15)) == {MeetingKind.RESULTS}
    assert cal.kinds_on("INE1", date(2026, 11, 30)) == {MeetingKind.OTHER}
    assert cal.has_results_or_fundraise("INE2", date(2026, 12, 15))
    assert cal.next_results_date("INE1") == date(2026, 12, 15)


@pytest.mark.parametrize(
    ("purpose", "kind"),
    [
        ("BONUS 1:1", ActionKind.BONUS),
        (
            "FACE VALUE SPLIT (SUB-DIVISION) - FROM RS 5/- PER SHARE TO RS 2/- PER SHARE",
            ActionKind.SPLIT,
        ),
        ("DIVIDEND - RE 0.75 PER SHARE", ActionKind.DIVIDEND),
        ("Payment of Interest", ActionKind.DEBT),
        ("RIGHTS 1:5 @ PREMIUM RS 90/-", ActionKind.RIGHTS),
        ("ANNUAL GENERAL MEETING", ActionKind.OTHER),
    ],
)
def test_classify_action(purpose: str, kind: ActionKind) -> None:
    assert classify_action(purpose) is kind


def test_dividend_vetoes() -> None:
    assert dividend_paise("DIVIDEND - RE 0.75 PER SHARE") == 75
    assert (
        dividend_paise("FINAL DIVIDEND - RS 10 PER SHARE / SPECIAL DIVIDEND - RS 15 PER SHARE")
        == 2500
    )
    assert not ex_date_veto("DIVIDEND - RE 0.75 PER SHARE", 15_000)  # 0.5% of price
    assert ex_date_veto("SPECIAL DIVIDEND - RS 60 PER SHARE", 100_000)  # 6% of price
    assert ex_date_veto("BONUS 1:1", None)
    assert ex_date_veto("SPECIAL DIVIDEND", None)  # unknown amount: fail closed
    assert not ex_date_veto("Payment of Interest", 10_000)
