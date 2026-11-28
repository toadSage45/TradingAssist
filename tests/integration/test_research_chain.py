from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from datetime import date, datetime
from pathlib import Path

import asyncpg
import httpx
import pytest

from tradeassist.core.clock import IST, SimClock
from tradeassist.infrastructure.feeds.ledger import LedgerEntry
from tradeassist.infrastructure.feeds.rss import FeedItem, FeedSource
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client
from tradeassist.research.adapters import AttachmentFetcher, IndexAdapter, RegimeAdapter
from tradeassist.research.config import ResearchConfig
from tradeassist.research.documents.extract import extract_pdf
from tradeassist.research.documents.store import AttachmentStore
from tradeassist.research.retrieval.embeddings import HashingEmbedder
from tradeassist.research.stage0 import cache_participant_oi
from tradeassist.research.storage import ResearchRepository

pytestmark = pytest.mark.integration
GOLDEN = Path(__file__).resolve().parents[1] / "golden"
NOW = datetime(2026, 11, 28, 16, 0, tzinfo=IST)
PDF_URL = "https://nsearchives.nseindia.com/corporate/SEAMECLTD_28112026145542_Workorder.pdf"
OI_URL = "https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_27112026.csv"


def handler(request: httpx.Request) -> httpx.Response:
    if str(request.url) == PDF_URL:
        return httpx.Response(200, content=(GOLDEN / "pdfs" / "seamec_work_order.pdf").read_bytes())
    if str(request.url) == OI_URL:
        return httpx.Response(
            200, content=(GOLDEN / "nse_files" / "fao_participant_oi_27112026.csv").read_bytes()
        )
    return httpx.Response(404)


async def _run[T](clock: SimClock, coro: Awaitable[T]) -> T:
    task = asyncio.ensure_future(coro)
    await clock.advance(30)
    return await task


async def test_pdf_to_retrieval_and_stage0(research_db: str, tmp_path: Path) -> None:
    clock = SimClock(NOW)
    pool = await asyncpg.create_pool(research_db, min_size=1, max_size=2)
    assert pool is not None
    try:
        repo = ResearchRepository(pool)
        http = PoliteHttpClient(clock, make_async_client(httpx.MockTransport(handler)))
        fetcher = AttachmentFetcher(clock, http, AttachmentStore(tmp_path), repo)
        data = await _run(clock, fetcher(PDF_URL))
        doc = extract_pdf(data, ocr=None)
        item = FeedItem(
            FeedSource.NSE_ANNOUNCEMENTS, "Seamec Limited", PDF_URL,
            "Letter of Award to Adsun Offshore", NOW, subject="Awarding of order(s)",
        )  # fmt: skip
        entry = LedgerEntry(item, "INE497B01018", "SEAMECLTD", NOW)
        index = IndexAdapter(clock, repo, HashingEmbedder(), fetcher, ResearchConfig())
        await index.index(entry, "ORDER_WIN", doc)
        assert (
            await pool.fetchval("SELECT count(*) FROM document_chunks WHERE symbol = 'SEAMECLTD'")
            > 0
        )
        assert await pool.fetchval("SELECT status FROM extracted_texts") == "OK"
        context = await index.context("SEAMECLTD", "Adsun diving vessel award", NOW)
        assert context
        assert any("Adsun" in c for c in context)

        assert await _run(clock, cache_participant_oi(http, repo, date(2026, 11, 27)))
        history = await RegimeAdapter(repo).oi_history(date(2026, 11, 27))
        assert (history[-1].fii_long, history[-1].fii_short) == (36644, 129516)
        assert not await _run(clock, cache_participant_oi(http, repo, date(2026, 11, 26)))  # 404
    finally:
        await pool.close()
