from __future__ import annotations

from datetime import datetime, timedelta

import asyncpg
import pytest

from tests.unit.test_feeds import feed
from tradeassist.core.clock import IST
from tradeassist.domain.feed_health import PollRecord
from tradeassist.infrastructure.feeds.ledger import LedgerEntry, PollResult, PostgresLedger
from tradeassist.infrastructure.feeds.rss import FeedSource

pytestmark = pytest.mark.integration
SEEN = datetime(2026, 12, 7, 8, 0, tzinfo=IST)


async def test_ledger_insert_dedup_and_polls(migrated_db: str) -> None:
    pool = await asyncpg.create_pool(migrated_db, min_size=1, max_size=2)
    assert pool is not None
    try:
        await pool.execute("TRUNCATE public.rss_ledger, public.collector_polls")
        ledger = PostgresLedger(pool)
        items = feed(FeedSource.NSE_CORPORATE_ACTIONS) + feed(FeedSource.BSE_BOARD_MEETINGS)
        entries = [LedgerEntry(i, None, None, SEEN) for i in items]
        assert len(await ledger.insert(entries)) == len(items)
        assert await ledger.insert(entries) == []
        row = await pool.fetchrow(
            "SELECT company, ex_date, purpose FROM public.rss_ledger"
            " WHERE source = 'NSE_CA' ORDER BY seq LIMIT 1"
        )
        assert row is not None
        assert tuple(row) == ("Tech Mahindra Limited", items[0].ex_date, "BONUS 1:1")
        poll = PollRecord(
            "NSE_CA", SEEN, SEEN + timedelta(seconds=1), True, SEEN - timedelta(days=1)
        )
        await ledger.record_poll(PollResult(poll, 200, len(items), 0))
        assert await ledger.polls_since(SEEN - timedelta(hours=1)) == [poll]
    finally:
        await pool.close()
