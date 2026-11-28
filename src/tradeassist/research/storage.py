"""Research-node persistence (Postgres 18 + pgvector)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

import asyncpg

from tradeassist.domain.fii_regime import CashFlowDay, IndexFuturesOI
from tradeassist.research.documents.chunking import CHUNKER_VERSION, Chunk
from tradeassist.research.documents.extract import EXTRACTOR_VERSION, ExtractedDocument
from tradeassist.research.retrieval.embeddings import to_vector_literal


@dataclass(frozen=True, slots=True)
class AnnouncementRow:
    dedup_key: str
    source: str
    symbol: str
    isin: str
    published_at: datetime
    subject: str | None
    description: str
    link: str
    tier0_category: str
    tier0_action: str
    tier0_veto_reason: str | None
    attachment_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class LlmCallLog:
    run_id: str
    trade_date: date
    symbol: str | None
    provider: str
    model: str
    prompt_sha256: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    used_fallback: bool
    error_code: str | None
    created_at: datetime


class ResearchRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    async def upsert_attachment(
        self, sha: str, path: str, size: int, url: str, seen: datetime
    ) -> None:
        await self.pool.execute(
            "INSERT INTO attachments (sha256, local_path, size_bytes, source_url, first_seen_at)"
            " VALUES ($1, $2, $3, $4, $5) ON CONFLICT (sha256) DO NOTHING",
            sha, path, size, url, seen,
        )  # fmt: skip

    async def upsert_announcements(
        self, rows: Sequence[AnnouncementRow], ingested: datetime
    ) -> int:
        new = 0
        async with self.pool.acquire() as conn, conn.transaction():
            for r in rows:
                inserted = await conn.fetchval(
                    "INSERT INTO announcements (dedup_key, source, symbol, isin, published_at,"
                    " subject, description, link, tier0_category, tier0_action, tier0_veto_reason,"
                    " attachment_sha256, ingested_at)"
                    " VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)"
                    " ON CONFLICT (dedup_key) DO UPDATE SET attachment_sha256 ="
                    " COALESCE(EXCLUDED.attachment_sha256, announcements.attachment_sha256),"
                    " tier0_category = EXCLUDED.tier0_category,"
                    " tier0_action = EXCLUDED.tier0_action,"
                    " tier0_veto_reason = EXCLUDED.tier0_veto_reason"
                    " RETURNING (xmax = 0)",  # true only for a fresh insert
                    r.dedup_key, r.source, r.symbol, r.isin, r.published_at, r.subject,
                    r.description, r.link, r.tier0_category, r.tier0_action, r.tier0_veto_reason,
                    r.attachment_sha256, ingested,
                )  # fmt: skip
                new += bool(inserted)
        return new

    async def save_extraction(self, sha: str, doc: ExtractedDocument, at: datetime) -> None:
        await self.pool.execute(
            "INSERT INTO extracted_texts (attachment_sha256, extractor_version, page_count,"
            " char_count, ocr_used, text_body, status, extracted_at)"
            " VALUES ($1,$2,$3,$4,$5,$6,$7,$8) ON CONFLICT (attachment_sha256, extractor_version)"
            " DO UPDATE SET text_body = EXCLUDED.text_body, status = EXCLUDED.status,"
            " char_count = EXCLUDED.char_count, ocr_used = EXCLUDED.ocr_used",
            sha, EXTRACTOR_VERSION, doc.page_count, doc.char_count, doc.ocr_used, doc.text,
            doc.status.value, at,
        )  # fmt: skip

    async def replace_chunks(
        self,
        sha: str,
        symbol: str,
        published_at: datetime,
        category: str,
        chunks: Sequence[Chunk],
        embeddings: Sequence[Sequence[float]],
    ) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("one embedding per chunk")
        async with self.pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "DELETE FROM document_chunks WHERE attachment_sha256 = $1 AND chunker_version = $2",
                sha, CHUNKER_VERSION,
            )  # fmt: skip
            await conn.executemany(
                "INSERT INTO document_chunks (attachment_sha256, symbol, published_at,"
                " filing_category, page_start, page_end, section_title, is_table, ocr_used,"
                " token_count, chunker_version, chunk_idx, content, embedding)"
                " VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14::halfvec)",
                [
                    (sha, symbol, published_at, category, c.page_start, c.page_end, c.section,
                     c.is_table, c.ocr_used, c.token_count, CHUNKER_VERSION, c.idx, c.content,
                     to_vector_literal(e))
                    for c, e in zip(chunks, embeddings, strict=True)
                ],
            )  # fmt: skip

    async def log_llm_call(self, log: LlmCallLog) -> None:
        await self.pool.execute(
            "INSERT INTO llm_call_logs (run_id, trade_date, symbol, provider, model, prompt_sha256,"
            " input_tokens, output_tokens, latency_ms, used_fallback, error_code, created_at)"
            " VALUES ($1::uuid,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)",
            log.run_id, log.trade_date, log.symbol, log.provider, log.model, log.prompt_sha256,
            log.input_tokens, log.output_tokens, log.latency_ms, log.used_fallback,
            log.error_code, log.created_at,
        )  # fmt: skip

    async def llm_usage(self, trade_date: date, provider: str) -> tuple[int, int]:
        """(calls, tokens) used today for the quota guard."""
        row = await self.pool.fetchrow(
            "SELECT count(*) AS calls, coalesce(sum(input_tokens + output_tokens), 0) AS tokens"
            " FROM llm_call_logs WHERE trade_date = $1 AND provider = $2",
            trade_date, provider,
        )  # fmt: skip
        assert row is not None  # noqa: S101 - aggregate always returns a row
        return int(row["calls"]), int(row["tokens"])

    async def put_participant_oi(self, trade_date: date, oi: IndexFuturesOI) -> None:
        await self.pool.execute(
            "INSERT INTO participant_oi_daily VALUES ($1,$2,$3,$4,$5) ON CONFLICT (trade_date)"
            " DO UPDATE SET fii_long = EXCLUDED.fii_long, fii_short = EXCLUDED.fii_short,"
            " client_long = EXCLUDED.client_long, client_short = EXCLUDED.client_short",
            trade_date, oi.fii_long, oi.fii_short, oi.client_long, oi.client_short,
        )  # fmt: skip

    async def participant_oi_history(self, until: date, days: int = 6) -> list[IndexFuturesOI]:
        rows = await self.pool.fetch(
            "SELECT * FROM (SELECT * FROM participant_oi_daily WHERE trade_date <= $1"
            " ORDER BY trade_date DESC LIMIT $2) t ORDER BY trade_date",
            until, days,
        )  # fmt: skip
        return [
            IndexFuturesOI(r["fii_long"], r["fii_short"], r["client_long"], r["client_short"])
            for r in rows
        ]

    async def put_cash_flow(self, trade_date: date, flow: CashFlowDay) -> None:
        await self.pool.execute(
            "INSERT INTO fii_dii_cash_daily VALUES ($1,$2,$3) ON CONFLICT (trade_date)"
            " DO UPDATE SET fii_net_cr = EXCLUDED.fii_net_cr, dii_net_cr = EXCLUDED.dii_net_cr",
            trade_date, flow.fii_net_cr, flow.dii_net_cr,
        )  # fmt: skip

    async def cash_flow_history(self, until: date, days: int = 3) -> list[CashFlowDay]:
        rows = await self.pool.fetch(
            "SELECT * FROM (SELECT * FROM fii_dii_cash_daily WHERE trade_date <= $1"
            " ORDER BY trade_date DESC LIMIT $2) t ORDER BY trade_date",
            until, days,
        )  # fmt: skip
        return [CashFlowDay(r["fii_net_cr"], r["dii_net_cr"]) for r in rows]
