"""Derived results / board-meeting calendar and corporate-action vetoes (Phase 1.1, 1A-bis).

No compliant ₹0 event-calendar API exists, so the calendar is built from Reg 29 prior
intimations seen on the official feeds:

* NSE ``Board_Meetings.xml`` / BSE ``BoardMeetingsFeed.xml`` carry an explicit meeting date;
* "Board Meeting Intimation" items in the announcement feeds carry it only in free text,
  where quarter-end dates ("half year ended 30th September 2026") must not be mistaken
  for the meeting date.

Postponements: per (ISIN, kind) the **latest-announced** intimation wins, so a revised
date overwrites the earlier one. "Outcome of board meeting" items describe a meeting that
has already happened and are never intimations.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

_MONTHS = {
    name: i
    for i, names in enumerate(
        (
            ("JAN", "JANUARY"), ("FEB", "FEBRUARY"), ("MAR", "MARCH"), ("APR", "APRIL"),
            ("MAY",), ("JUN", "JUNE"), ("JUL", "JULY"), ("AUG", "AUGUST"),
            ("SEP", "SEPT", "SEPTEMBER"), ("OCT", "OCTOBER"), ("NOV", "NOVEMBER"),
            ("DEC", "DECEMBER"),
        ),
        1,
    )
    for name in names
}  # fmt: skip
_MON = r"(?P<mon>[A-Za-z]{3,9})"
_PATTERNS = (
    re.compile(rf"\b(?P<d>\d{{1,2}})(?:st|nd|rd|th)?[\s\-]+{_MON}[\s,\-]+(?P<y>\d{{4}})\b"),
    re.compile(rf"\b{_MON}\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?,?\s+(?P<y>\d{{4}})\b"),
    re.compile(r"\b(?P<d>\d{1,2})[/.](?P<m>\d{1,2})[/.](?P<y>\d{4})\b"),
)
_MEETING_CUE = re.compile(
    r"(held|scheduled|convened|to be held|will be held|meeting)\s+(on|for)?\s*"
    r"(\w+day,?\s*)?(the\s*)?$",
    re.IGNORECASE,
)
_PERIOD_CUE = re.compile(
    r"(ended|ending|end|as on|as at|dated|period|upto|up to)\s*(on)?\s*$", re.I
)
_OUTCOME = re.compile(r"\boutcome\b", re.IGNORECASE)
_INTIMATION = re.compile(
    r"board meeting intimation|prior intimation|intimation of board meeting|notice of board meeting"
    r"|meeting of the board of directors .{0,40}(scheduled|to be held|will be held)",
    re.IGNORECASE,
)
_RESULTS = re.compile(
    r"financial results?|quarterly results?|audited results?|unaudited|results", re.I
)
_FUNDRAISE = re.compile(
    r"fund.?rais|\bqip\b|qualified institution|preferential|rights issue|buy.?back"
    r"|issue of (equity|securities|shares|warrants)|warrants",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class FoundDate:
    value: date
    start: int


def find_dates(text: str) -> list[FoundDate]:
    found: dict[int, FoundDate] = {}
    for pattern in _PATTERNS:
        for m in pattern.finditer(text):
            groups = m.groupdict()
            month = (
                int(groups["m"])
                if groups.get("m")
                else _MONTHS.get((groups.get("mon") or "").upper())
            )
            if not month:
                continue
            try:
                value = date(int(groups["y"]), month, int(groups["d"]))
            except ValueError:
                continue
            found.setdefault(m.start(), FoundDate(value, m.start()))
    return [found[k] for k in sorted(found)]


def extract_meeting_date(text: str, announced: date) -> date | None:
    """The meeting date in a free-text intimation, or None if it cannot be told apart."""
    cued: list[date] = []
    neutral: list[date] = []
    for found in find_dates(text):
        if found.value < announced:
            continue  # Reg 29 notice is always for a future meeting
        before = text[max(0, found.start - 40) : found.start]
        if _PERIOD_CUE.search(before):
            continue  # "half year ended 30th September 2026"
        (cued if _MEETING_CUE.search(before) else neutral).append(found.value)
    if cued:
        return cued[0]
    return neutral[0] if len(set(neutral)) == 1 else None


class MeetingKind(StrEnum):
    RESULTS = "RESULTS"
    FUNDRAISE = "FUNDRAISE"
    OTHER = "OTHER"


def classify_purpose(text: str) -> frozenset[MeetingKind]:
    kinds = set()
    if _RESULTS.search(text):
        kinds.add(MeetingKind.RESULTS)
    if _FUNDRAISE.search(text):
        kinds.add(MeetingKind.FUNDRAISE)
    return frozenset(kinds or {MeetingKind.OTHER})


@dataclass(frozen=True, slots=True)
class Intimation:
    isin: str
    meeting_date: date
    kinds: frozenset[MeetingKind]
    announced_at: datetime
    source: str


def intimation_from_item(
    *,
    isin: str | None,
    source: str,
    subject: str | None,
    description: str,
    purpose: str | None,
    meeting_date: date | None,
    published_at: datetime | None,
    first_seen_at: datetime,
) -> Intimation | None:
    """Turn one ledger row into an intimation (None if it is not one)."""
    if isin is None:
        return None
    announced = published_at or first_seen_at
    text = " ".join(p for p in (subject, purpose, description) if p)
    if source in ("NSE_BM", "BSE_BM"):
        if meeting_date is None:
            return None
        return Intimation(isin, meeting_date, classify_purpose(text), announced, source)
    if source in ("NSE_ANN", "BSE_ANN"):
        if _OUTCOME.search(text) or not _INTIMATION.search(text):
            return None
        found = extract_meeting_date(description, announced.date())
        if found is None:
            return None
        return Intimation(isin, found, classify_purpose(text), announced, source)
    return None


class BoardMeetingCalendar:
    def __init__(self, intimations: Iterable[Intimation]) -> None:
        latest: dict[tuple[str, MeetingKind], Intimation] = {}
        others: set[tuple[str, date]] = set()
        for item in sorted(intimations, key=lambda i: i.announced_at):
            for kind in item.kinds:
                if kind is MeetingKind.OTHER:
                    others.add((item.isin, item.meeting_date))
                else:
                    latest[(item.isin, kind)] = item  # later announcement overwrites
        self._by_day: dict[tuple[str, date], set[MeetingKind]] = {}
        for (isin, kind), item in latest.items():
            self._by_day.setdefault((isin, item.meeting_date), set()).add(kind)
        for isin, day in others:
            self._by_day.setdefault((isin, day), set()).add(MeetingKind.OTHER)
        self._latest = latest

    def kinds_on(self, isin: str, day: date) -> frozenset[MeetingKind]:
        return frozenset(self._by_day.get((isin, day), set()))

    def has_results_or_fundraise(self, isin: str, day: date) -> bool:
        return bool(self.kinds_on(isin, day) & {MeetingKind.RESULTS, MeetingKind.FUNDRAISE})

    def next_results_date(self, isin: str) -> date | None:
        item = self._latest.get((isin, MeetingKind.RESULTS))
        return item.meeting_date if item else None


class ActionKind(StrEnum):
    SPLIT = "SPLIT"
    BONUS = "BONUS"
    RIGHTS = "RIGHTS"
    DEMERGER = "DEMERGER"
    MERGER = "MERGER"
    BUYBACK = "BUYBACK"
    DIVIDEND = "DIVIDEND"
    DEBT = "DEBT"
    OTHER = "OTHER"


_ACTION_RULES: tuple[tuple[re.Pattern[str], ActionKind], ...] = (
    (re.compile(r"interest|redemption|debenture|\bncd\b", re.I), ActionKind.DEBT),
    (re.compile(r"split|sub-?division|consolidation", re.I), ActionKind.SPLIT),
    (re.compile(r"bonus", re.I), ActionKind.BONUS),
    (re.compile(r"rights", re.I), ActionKind.RIGHTS),
    (re.compile(r"demerger|spin.?off", re.I), ActionKind.DEMERGER),
    (re.compile(r"amalgamation|merger|scheme of arrangement|open offer", re.I), ActionKind.MERGER),
    (re.compile(r"buy.?back", re.I), ActionKind.BUYBACK),
    (re.compile(r"dividend", re.I), ActionKind.DIVIDEND),
)
_STRUCTURAL = frozenset(
    {ActionKind.SPLIT, ActionKind.BONUS, ActionKind.RIGHTS, ActionKind.DEMERGER, ActionKind.MERGER}
)
_AMOUNT = re.compile(r"\b(?:RS|RE|INR|₹)\.?\s*([0-9]+(?:\.[0-9]{1,2})?)", re.I)
SPECIAL_DIVIDEND_FRACTION = 0.05


def classify_action(purpose: str) -> ActionKind:
    for pattern, kind in _ACTION_RULES:
        if pattern.search(purpose):
            return kind
    return ActionKind.OTHER


def dividend_paise(purpose: str) -> int | None:
    """``DIVIDEND - RE 0.75 PER SHARE`` -> 75 (sum of all amounts, e.g. final + special)."""
    amounts = _AMOUNT.findall(purpose)
    if not amounts:
        return None
    total = 0
    for amount in amounts:
        rupees, _, fraction = amount.partition(".")
        total += int(rupees) * 100 + int((fraction + "00")[:2])
    return total


def ex_date_veto(purpose: str, prev_close_paise: int | None) -> bool:
    """Hard veto 6: structural corporate action, or a dividend >= 5% of price, ex today."""
    kind = classify_action(purpose)
    if kind in _STRUCTURAL:
        return True
    if kind is ActionKind.DIVIDEND:
        amount = dividend_paise(purpose)
        if amount is None or prev_close_paise is None:
            return "special" in purpose.lower()
        return amount >= SPECIAL_DIVIDEND_FRACTION * prev_close_paise
    return False
