from __future__ import annotations

from datetime import date, datetime

import pytest
from redis.asyncio import Redis

from tradeassist.apps.collector.intraday import IntradayFilingLoop, escalation_key, intraday_vetoes
from tradeassist.apps.collector.service import CycleReport
from tradeassist.core.clock import IST, SimClock
from tradeassist.infrastructure.feeds.ledger import LedgerEntry
from tradeassist.infrastructure.feeds.rss import FeedItem, FeedSource

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 7, 11, 5, tzinfo=IST)


def _entry(
    symbol: str, subject: str, description: str, source: FeedSource = FeedSource.NSE_ANNOUNCEMENTS
) -> LedgerEntry:
    return LedgerEntry(
        FeedItem(source, symbol, "https://x/y.pdf", description, NOW, subject=subject),
        "INE0",
        symbol,
        NOW,
    )


async def test_intraday_vetoes_and_escalations(valkey: Redis) -> None:
    loop = IntradayFilingLoop(SimClock(NOW), valkey, lambda: frozenset({"AAA", "BBB"}))
    report = CycleReport(new_entries=[
        _entry("AAA", "Resignation", "Resignation of Statutory Auditors with immediate effect"),
        _entry("BBB", "Awarding of order(s)/contract(s)", "Letter of award worth Rs 300 crore"),
        _entry("ZZZ", "Resignation", "Resignation of CFO"),  # not F&O: ignored
        _entry("BBB", "Trading Window", "Closure of trading window"),  # routine: ignored
    ])  # fmt: skip
    assert await loop(report) == ["AAA"]
    vetoes = await intraday_vetoes(valkey, date(2026, 12, 7), "AAA")
    assert vetoes[0]["reason"] == "GOVERNANCE_SHOCK"
    assert await intraday_vetoes(valkey, date(2026, 12, 7), "BBB") == []
    queued = await valkey.lrange(escalation_key(date(2026, 12, 7)), 0, -1)
    assert len(queued) == 1
    assert b"ORDER_WIN" in queued[0]
