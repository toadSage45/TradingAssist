from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from tradeassist.core.clock import IST
from tradeassist.domain.instruments import Instrument, MasterSnapshot
from tradeassist.domain.issuers import IssuerDirectory, normalize_company_name
from tradeassist.domain.money import Paise
from tradeassist.infrastructure.feeds.rss import (
    FeedParseError,
    FeedSource,
    parse_date,
    parse_feed,
    parse_ist_datetime,
)

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "feeds"
FILES = {
    FeedSource.NSE_ANNOUNCEMENTS: "nse_announcements.xml",
    FeedSource.NSE_BOARD_MEETINGS: "nse_board_meetings.xml",
    FeedSource.NSE_CORPORATE_ACTIONS: "nse_corporate_actions.xml",
    FeedSource.NSE_FINANCIAL_RESULTS: "nse_financial_results.xml",
    FeedSource.BSE_ANNOUNCEMENTS: "bse_announcements.xml",
    FeedSource.BSE_BOARD_MEETINGS: "bse_board_meetings.xml",
    FeedSource.BSE_CORPORATE_ACTIONS: "bse_corporate_actions.xml",
}


def feed(source: FeedSource) -> list:  # type: ignore[type-arg]
    return parse_feed(source, (GOLDEN / FILES[source]).read_bytes())


def test_dates() -> None:
    assert parse_date("Meeting Date: 30-Nov-2026") == date(2026, 11, 30)
    assert parse_date("EX Date : 27 Nov, 2026") == date(2026, 11, 27)
    assert parse_date("no date") is None
    assert parse_date("31-Feb-2026") is None
    assert parse_ist_datetime("28-Nov-2026 15:36:09") == datetime(
        2026, 11, 28, 15, 36, 9, tzinfo=IST
    )


def test_nse_announcements() -> None:
    items = feed(FeedSource.NSE_ANNOUNCEMENTS)
    assert len(items) == 240
    first = items[0]
    assert first.company == "Khfm Hospitality And Facility Management Services Limited"
    assert first.subject == "Outcome of Board Meeting"
    assert "financial results" in first.description
    assert first.published_at == datetime(2026, 11, 28, 15, 36, 9, tzinfo=IST)
    assert len({i.dedup_key for i in items}) == len(items)


def test_nse_board_meetings_include_reschedule() -> None:
    items = feed(FeedSource.NSE_BOARD_MEETINGS)
    assert [i.meeting_date for i in items] == [
        date(2026, 11, 30),
        date(2026, 12, 15),
        date(2026, 12, 15),
    ]
    assert "re-scheduled" in items[2].description


def test_nse_corporate_actions() -> None:
    techm = feed(FeedSource.NSE_CORPORATE_ACTIONS)[0]
    assert techm.company == "Tech Mahindra Limited"
    assert techm.ex_date == date(2026, 11, 30)
    assert techm.purpose == "BONUS 1:1"
    assert techm.series == "EQ"


def test_bse_feeds() -> None:
    ann = feed(FeedSource.BSE_ANNOUNCEMENTS)
    assert ann[0].company == "Transrail Lighting Ltd"
    assert ann[0].bse_code == "544317"
    assert ann[0].subject == "Intimation of Pendency of litigation"
    meetings = feed(FeedSource.BSE_BOARD_MEETINGS)
    assert meetings[2].company == "EBIX Ltd"
    assert meetings[2].meeting_date == date(2026, 11, 28)
    assert meetings[2].purpose == "Quarterly Results"
    actions = feed(FeedSource.BSE_CORPORATE_ACTIONS)
    assert actions[0].company == "L&T Finance Ltd"
    assert actions[0].ex_date == date(2026, 11, 27)
    assert actions[0].segment == "Debt/Others"


def test_financial_results_feed() -> None:
    items = feed(FeedSource.NSE_FINANCIAL_RESULTS)
    assert items[0].purpose == "First Quarter"


@pytest.mark.parametrize("raw", [b"<html>Access Denied</html>", b"not xml", b"<rss></rss>"])
def test_bad_feed_raises(raw: bytes) -> None:
    with pytest.raises(FeedParseError):
        parse_feed(FeedSource.NSE_ANNOUNCEMENTS, raw)


def _inst(
    isin: str, symbol: str, legal: str, name: str, bse: str | None = None, series: str = "EQ"
) -> Instrument:
    tokens = {"bse": bse} if bse else {}
    return Instrument(
        isin,
        symbol,
        name,
        series,
        Paise(5),
        False,
        False,
        True,
        broker_tokens=tokens,
        legal_name=legal,
    )


DIRECTORY = IssuerDirectory(
    MasterSnapshot(
        date(2026, 11, 30),
        {
            "INE00KHFM001": _inst(
                "INE00KHFM001",
                "KHFM",
                "KHFM HOSPITALITY AND FACILITY MANAGEMENT SERVICES LIMITED",
                "KHFM HOS FAC MANA SER LTD",
            ),
            "INE669C01036": _inst(
                "INE669C01036", "TECHM", "TECH MAHINDRA LIMITED", "TECH MAHINDRA LIMITED", "532755"
            ),
            "INE454P01035": _inst(
                "INE454P01035",
                "TRANSRAILL",
                "TRANSRAIL LIGHTING LIMITED",
                "TRANSRAIL LIGHTING LTD",
                "544317",
            ),
            "INE101A01026": _inst(
                "INE101A01026", "M&M", "MAHINDRA & MAHINDRA LIMITED", "MAHINDRA & MAHINDRA LTD"
            ),
            "INE0CRE01011": _inst(
                "INE0CRE01011", "CREATIVE", "CREATIVE NEWTECH LTD", "CREATIVE NEWTECH"
            ),
        },
    )
)


def test_name_normalisation() -> None:
    assert normalize_company_name("Mahindra & Mahindra Ltd.") == "MAHINDRA AND MAHINDRA LIMITED"
    assert normalize_company_name("The Ramco Cements Ltd") == "RAMCO CEMENTS LIMITED"


def test_directory_resolves_real_feed_items() -> None:
    nse = feed(FeedSource.NSE_ANNOUNCEMENTS)
    khfm = DIRECTORY.resolve("NSE", nse[0].company, nse[0].link, None)
    assert khfm is not None
    assert khfm.symbol == "KHFM"
    techm = feed(FeedSource.NSE_CORPORATE_ACTIONS)[0]
    assert DIRECTORY.resolve("NSE", techm.company, techm.link, None).symbol == "TECHM"  # type: ignore[union-attr]
    bse = feed(FeedSource.BSE_ANNOUNCEMENTS)[0]
    assert DIRECTORY.resolve("BSE", bse.company, bse.link, bse.bse_code).symbol == "TRANSRAILL"  # type: ignore[union-attr]
    assert DIRECTORY.resolve_nse("Mahindra and Mahindra Limited").symbol == "M&M"  # type: ignore[union-attr]
    # file-name fallback when the title does not match a legal name
    link = (
        "https://nsearchives.nseindia.com/corporate/CREATIVE_28112026153108_Scrutinisers_Report.pdf"
    )
    assert DIRECTORY.resolve_nse("Creative Newtech Ltd (renamed)", link).symbol == "CREATIVE"  # type: ignore[union-attr]
    assert DIRECTORY.resolve_nse("HDFC Mutual Fund - HDFC FMP - Series 46") is None
