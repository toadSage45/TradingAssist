"""Ledger stores for the collector: Postgres (production) and in-memory (tests)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import asyncpg

from tradeassist.domain.feed_health import PollRecord
from tradeassist.infrastructure.feeds.rss import FeedItem, FeedSource


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    item: FeedItem
    isin: str | None
    symbol: str | None
    first_seen_at: datetime


@dataclass(frozen=True, slots=True)
class PollResult:
    record: PollRecord
    http_status: int | None
    items_total: int
    items_new: int
    error: str | None = None


class LedgerStore(Protocol):
    async def insert(self, entries: Sequence[LedgerEntry]) -> list[str]:
        """Insert unseen entries; returns the dedup keys that were new."""
        ...

    async def record_poll(self, result: PollResult) -> None: ...


class MemoryLedger:
    def __init__(self) -> None:
        self.entries: dict[str, LedgerEntry] = {}
        self.polls: list[PollResult] = []

    async def insert(self, entries: Sequence[LedgerEntry]) -> list[str]:
        new: list[str] = []
        for entry in entries:
            if entry.item.dedup_key not in self.entries:
                self.entries[entry.item.dedup_key] = entry
                new.append(entry.item.dedup_key)
        return new

    async def record_poll(self, result: PollResult) -> None:
        self.polls.append(result)


_INSERT = """
INSERT INTO public.rss_ledger (dedup_key, source, isin, symbol, company, bse_code, subject,
    description, link, published_at, meeting_date, purpose, ex_date, series, segment,
    first_seen_at)
SELECT * FROM unnest($1::text[], $2::text[], $3::text[], $4::text[], $5::text[], $6::text[],
    $7::text[], $8::text[], $9::text[], $10::timestamptz[], $11::date[], $12::text[],
    $13::date[], $14::text[], $15::text[], $16::timestamptz[])
ON CONFLICT (dedup_key) DO NOTHING
"""


class PostgresLedger:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def insert(self, entries: Sequence[LedgerEntry]) -> list[str]:
        if not entries:
            return []
        cols: list[list[object]] = [[] for _ in range(16)]
        for e in entries:
            i = e.item
            values = (
                i.dedup_key, i.source.value, e.isin, e.symbol, i.company, i.bse_code, i.subject,
                i.description, i.link, i.published_at, i.meeting_date, i.purpose, i.ex_date,
                i.series, i.segment, e.first_seen_at,
            )  # fmt: skip
            for col, value in zip(cols, values, strict=True):
                col.append(value)
        rows = await self._pool.fetch(_INSERT + " RETURNING dedup_key", *cols)
        return [r["dedup_key"] for r in rows]

    async def record_poll(self, result: PollResult) -> None:
        r = result.record
        await self._pool.execute(
            "INSERT INTO public.collector_polls (source, started_at, finished_at, ok,"
            " http_status, items_total, items_new, oldest_item_at, error)"
            " VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)",
            r.source,
            r.started_at,
            r.finished_at,
            r.ok,
            result.http_status,
            result.items_total,
            result.items_new,
            r.oldest_item_at,
            result.error,
        )

    async def polls_since(self, since: datetime) -> list[PollRecord]:
        rows = await self._pool.fetch(
            "SELECT source, started_at, finished_at, ok, oldest_item_at"
            " FROM public.collector_polls WHERE finished_at >= $1 ORDER BY finished_at",
            since,
        )
        return [PollRecord(**dict(r)) for r in rows]


_SELECT = (
    "SELECT source, isin, symbol, company, bse_code, subject, description, link, published_at,"
    " meeting_date, purpose, ex_date, series, segment, first_seen_at FROM public.rss_ledger"
)


def _entry(r: asyncpg.Record) -> LedgerEntry:
    item = FeedItem(
        FeedSource(r["source"]), r["company"], r["link"], r["description"], r["published_at"],
        bse_code=r["bse_code"], subject=r["subject"], meeting_date=r["meeting_date"],
        purpose=r["purpose"], ex_date=r["ex_date"], series=r["series"], segment=r["segment"],
    )  # fmt: skip
    return LedgerEntry(
        item, r["isin"].strip() if r["isin"] else None, r["symbol"], r["first_seen_at"]
    )


class PostgresLedgerReader:
    """Read side for the research node (connects to execution Postgres over Tailscale)."""

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def entries_since(self, isins: Sequence[str], since: datetime) -> list[LedgerEntry]:
        rows = await self._pool.fetch(
            _SELECT
            + " WHERE isin = ANY($1::text[]) AND coalesce(published_at, first_seen_at) >= $2"
            " ORDER BY seq",
            list(isins),
            since,
        )
        return [_entry(r) for r in rows]

    async def polls_since(self, since: datetime) -> list[PollRecord]:
        return await PostgresLedger(self._pool).polls_since(since)
