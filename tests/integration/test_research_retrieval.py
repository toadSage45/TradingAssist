from __future__ import annotations

from datetime import date, datetime, timedelta

import asyncpg
import pytest

from tradeassist.core.clock import IST
from tradeassist.domain.fii_regime import CashFlowDay, IndexFuturesOI
from tradeassist.research.documents.chunking import chunk_document
from tradeassist.research.documents.extract import ExtractedDocument, ExtractionStatus, PageText
from tradeassist.research.retrieval.embeddings import HashingEmbedder
from tradeassist.research.retrieval.search import HybridRetriever
from tradeassist.research.storage import AnnouncementRow, ResearchRepository

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 7, 8, 30, tzinfo=IST)


def _doc(text: str) -> ExtractedDocument:
    return ExtractedDocument(ExtractionStatus.OK, 1, (PageText(1, text),))


async def test_store_chunks_and_hybrid_search(research_db: str) -> None:
    pool = await asyncpg.create_pool(research_db, min_size=1, max_size=2)
    assert pool is not None
    try:
        repo = ResearchRepository(pool)
        embedder = HashingEmbedder()
        filings = {
            "a" * 64: (
                "SEAMECLTD",
                "Letter of award for a diving support vessel charter worth Rs 450 crore",
            ),
            "b" * 64: ("SEAMECLTD", "Intimation of trading window closure for designated persons"),
            "c" * 64: (
                "OTHERCO",
                "Letter of award for a diving support vessel charter worth Rs 99 crore",
            ),
            "d" * 64: ("SEAMECLTD", "Old award of vessel charter from 2025"),
        }
        for sha, (symbol, text) in filings.items():
            published = NOW - (timedelta(days=10) if sha.startswith("d") else timedelta(hours=2))
            await repo.upsert_attachment(sha, f"/data/{sha}.pdf", 100, "https://x", NOW)
            chunks = chunk_document(
                _doc(text), symbol=symbol, category="ORDER_WIN", published=published.date()
            )
            vectors = embedder.embed_documents([c.content for c in chunks])
            await repo.replace_chunks(sha, symbol, published, "ORDER_WIN", chunks, vectors)
            await repo.replace_chunks(
                sha, symbol, published, "ORDER_WIN", chunks, vectors
            )  # idempotent
        hits = await HybridRetriever(pool, embedder).search(
            "SEAMECLTD", "award vessel charter crore", NOW
        )
        assert next(h.attachment_sha256 for h in hits) == "a" * 64  # best match first
        assert {h.attachment_sha256 for h in hits} <= {"a" * 64, "b" * 64}  # symbol + 36 h filter
        own = await pool.fetchval(
            "SELECT count(*) FROM document_chunks WHERE attachment_sha256 = ANY($1::text[])",
            list(filings),
        )
        assert own == 4  # replace_chunks is idempotent

        row = AnnouncementRow(
            "k" * 64, "NSE_ANN", "SEAMECLTD", "INE497B01018", NOW, "Awarding of order",
            "Letter of Award", "https://x", "ORDER_WIN", "BIAS", None,
        )  # fmt: skip
        assert await repo.upsert_announcements([row], NOW) == 1
        assert await repo.upsert_announcements([row], NOW) == 0

        for i in range(7):
            await repo.put_participant_oi(date(2026, 11, 20 + i), IndexFuturesOI(i, 1, 2, 3))
        history = await repo.participant_oi_history(date(2026, 11, 26))
        assert [h.fii_long for h in history] == [1, 2, 3, 4, 5, 6]
        await repo.put_cash_flow(date(2026, 11, 26), CashFlowDay(-1200.5, 900.0))
        assert await repo.cash_flow_history(date(2026, 11, 27)) == [CashFlowDay(-1200.5, 900.0)]
    finally:
        await pool.close()
