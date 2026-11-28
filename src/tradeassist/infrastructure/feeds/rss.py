"""Parsers for the official NSE and BSE RSS feeds (Phase 1.1 / 1.2).

Formats verified against live feeds on 2026-11-28 (golden copies in
``tests/golden/feeds/``). Observed buffer sizes: NSE announcements ~240 items (~15 h on a
quiet Saturday, far less on results days); NSE board meetings 3 items; BSE board meetings
7 items (today's meetings only). Hence the always-on collector.

* NSE items have **no symbol**: ``<title>`` is the company's legal name; announcements put
  the subject after ``|SUBJECT:`` in ``<description>``.
* BSE items carry the scrip code in ``<title>`` ("Name (544317)") and, for announcements,
  a ``<scripcode>`` element.
* Timestamps are IST without an offset (BSE's ``lastBuildDate`` says GMT but is IST).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from xml.etree.ElementTree import Element

from defusedxml import ElementTree

from tradeassist.core.clock import IST

_MONTHS = {
    m: i
    for i, m in enumerate(
        ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1
    )
}
_DATE = re.compile(r"(\d{1,2})[-\s]([A-Za-z]{3})[A-Za-z]*[-,\s]+(\d{4})")
_DATETIME = re.compile(r"(\d{1,2})-([A-Za-z]{3})-(\d{4})\s+(\d{2}):(\d{2}):(\d{2})")
_BSE_CODE = re.compile(r"\((\d{6})\)\s*(?:-|$)")


class FeedSource(StrEnum):
    NSE_ANNOUNCEMENTS = "NSE_ANN"
    NSE_BOARD_MEETINGS = "NSE_BM"
    NSE_CORPORATE_ACTIONS = "NSE_CA"
    NSE_FINANCIAL_RESULTS = "NSE_FR"
    BSE_ANNOUNCEMENTS = "BSE_ANN"
    BSE_BOARD_MEETINGS = "BSE_BM"
    BSE_CORPORATE_ACTIONS = "BSE_CA"

    @property
    def exchange(self) -> str:
        return self.value[:3]


FEED_URLS: dict[FeedSource, str] = {
    FeedSource.NSE_ANNOUNCEMENTS: "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml",
    FeedSource.NSE_BOARD_MEETINGS: "https://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml",
    FeedSource.NSE_CORPORATE_ACTIONS: "https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml",
    FeedSource.NSE_FINANCIAL_RESULTS: "https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml",
    FeedSource.BSE_ANNOUNCEMENTS: "https://www.bseindia.com/data/xml/announcements.xml",
    FeedSource.BSE_BOARD_MEETINGS: "https://beta.bseindia.com/Data/XML/BoardMeetingsFeed.xml",
    FeedSource.BSE_CORPORATE_ACTIONS: "https://www.bseindia.com/data/XML/CorpActionFeed.aspx",
}


class FeedParseError(ValueError):
    """The feed is not well-formed RSS (schema drift or an error page)."""


def parse_date(text: str) -> date | None:
    """``30-Nov-2026`` / ``27 Nov, 2026`` / ``28-November-2026`` -> date."""
    match = _DATE.search(text)
    if match is None:
        return None
    month = _MONTHS.get(match.group(2).upper())
    if month is None:
        return None
    try:
        return date(int(match.group(3)), month, int(match.group(1)))
    except ValueError:
        return None


def parse_ist_datetime(text: str) -> datetime | None:
    """``28-Nov-2026 15:36:09`` (IST, no offset) -> aware datetime."""
    match = _DATETIME.search(text)
    if match is None:
        return None
    month = _MONTHS.get(match.group(2).upper())
    if month is None:
        return None
    day, _, year, hh, mm, ss = match.groups()
    try:
        return datetime(int(year), month, int(day), int(hh), int(mm), int(ss), tzinfo=IST)
    except ValueError:
        return None


def _fields(description: str) -> dict[str, str]:
    """``KEY:value |KEY : value`` -> {KEY: value} (keys upper-cased, whitespace squashed)."""
    out: dict[str, str] = {}
    for part in description.split("|"):
        key, sep, value = part.partition(":")
        if sep:
            out[" ".join(key.split()).upper()] = " ".join(value.split())
    return out


@dataclass(frozen=True, slots=True)
class FeedItem:
    source: FeedSource
    company: str
    link: str
    description: str
    published_at: datetime | None
    bse_code: str | None = None
    subject: str | None = None
    meeting_date: date | None = None
    purpose: str | None = None
    ex_date: date | None = None
    series: str | None = None
    segment: str | None = None

    @property
    def dedup_key(self) -> str:
        """Stable across polls: the same item fetched twice has the same key."""
        stamp = self.published_at.isoformat() if self.published_at else ""
        raw = "|".join(
            (
                self.source.value,
                self.bse_code or "",
                self.link,
                self.company,
                self.description,
                stamp,
            )
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @property
    def text(self) -> str:
        """Everything a rule may match on (subject first)."""
        return " | ".join(p for p in (self.subject, self.purpose, self.description) if p)


def _text(item: Element, tag: str) -> str:
    return " ".join((item.findtext(tag) or "").split())


def _split_bse_title(title: str) -> tuple[str, str | None, str]:
    """``L&T Finance Ltd (936530) - EX Date : 27 Nov, 2026`` -> (company, code, rest)."""
    match = _BSE_CODE.search(title)
    if match is None:
        return title, None, ""
    return title[: match.start()].strip(), match.group(1), title[match.end() :].strip()


def _item(source: FeedSource, node: Element) -> FeedItem:
    title = _text(node, "title")
    description = _text(node, "description")
    link = _text(node, "link")
    published = parse_ist_datetime(_text(node, "pubDate"))
    fields = _fields(description)
    if source is FeedSource.NSE_ANNOUNCEMENTS:
        body, _, subject = description.partition("|SUBJECT:")
        return FeedItem(
            source, title, link, body.strip(), published, subject=subject.strip() or None
        )
    if source is FeedSource.NSE_BOARD_MEETINGS:
        body, _, _ = description.partition("|Meeting Date:")
        meeting = parse_date(fields.get("MEETING DATE", ""))
        return FeedItem(source, title, link, body.strip(), published, meeting_date=meeting)
    if source is FeedSource.NSE_CORPORATE_ACTIONS:
        company, _, ex_part = title.partition(" - Ex-Date:")
        return FeedItem(
            source,
            company.strip(),
            link,
            description,
            published,
            purpose=fields.get("PURPOSE"),
            ex_date=parse_date(ex_part),
            series=fields.get("SERIES"),
        )
    if source is FeedSource.NSE_FINANCIAL_RESULTS:
        return FeedItem(
            source, title, link, description, published, purpose=fields.get("RELATING TO")
        )
    company, code, rest = _split_bse_title(title)
    code = _text(node, "scripcode") or code
    if source is FeedSource.BSE_ANNOUNCEMENTS:
        return FeedItem(
            source, company, link, description, published, bse_code=code, subject=description
        )
    if source is FeedSource.BSE_BOARD_MEETINGS:
        return FeedItem(
            source,
            company,
            link,
            description,
            published,
            bse_code=code,
            meeting_date=parse_date(fields.get("MEETING DATE", "")),
            purpose=fields.get("PURPOSE"),
        )
    return FeedItem(  # BSE corporate actions
        source,
        company,
        link,
        description,
        published,
        bse_code=code,
        purpose=fields.get("PURPOSE"),
        ex_date=parse_date(rest),
        segment=fields.get("SEGMENT"),
    )


def parse_feed(source: FeedSource, raw: bytes) -> list[FeedItem]:
    try:
        root = ElementTree.fromstring(raw.lstrip(b"\xef\xbb\xbf").strip())
    except ElementTree.ParseError as exc:
        raise FeedParseError(f"{source.value}: not XML ({exc})") from exc
    if root.tag != "rss" or root.find("channel") is None:
        raise FeedParseError(f"{source.value}: not an RSS document (root <{root.tag}>)")
    return [_item(source, node) for node in root.iter("item")]
