"""Concrete implementations of the morning pipeline's ports (research node)."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime

from tradeassist.adapters.data.upstox import UpstoxDataClient
from tradeassist.core.clock import Clock
from tradeassist.domain.fii_regime import CashFlowDay, IndexFuturesOI
from tradeassist.domain.preopen import PreOpenQuote
from tradeassist.domain.tier0 import classify_filing
from tradeassist.infrastructure.feeds.ledger import LedgerEntry
from tradeassist.infrastructure.feeds.nse_files import (
    FO_SECBAN_CURRENT,
    BanList,
    NseFileError,
    parse_fo_secban,
)
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.research.config import ResearchConfig
from tradeassist.research.documents.chunking import chunk_document
from tradeassist.research.documents.extract import ExtractedDocument, extract_in_worker
from tradeassist.research.documents.store import AttachmentStore
from tradeassist.research.retrieval.embeddings import Embedder
from tradeassist.research.retrieval.search import HybridRetriever
from tradeassist.research.storage import AnnouncementRow, ResearchRepository


class BanListFetcher:
    def __init__(self, http: PoliteHttpClient) -> None:
        self._http = http

    async def __call__(self, day: date) -> BanList:
        result = await self._http.get(FO_SECBAN_CURRENT)
        if not result.ok:
            raise NseFileError(f"ban list HTTP {result.status}")
        return parse_fo_secban(result.content.decode("utf-8", errors="replace"))


class AttachmentFetcher:
    """Downloads a filing PDF (allow-listed hosts only) and stores it content-addressed."""

    def __init__(
        self, clock: Clock, http: PoliteHttpClient, store: AttachmentStore, repo: ResearchRepository
    ) -> None:
        self._clock = clock
        self._http = http
        self._store = store
        self._repo = repo
        self.sha_by_link: dict[str, str] = {}

    async def __call__(self, url: str) -> bytes:
        result = await self._http.get(url)
        if not result.ok:
            raise NseFileError(f"attachment HTTP {result.status}")
        sha, path = self._store.put(result.content)
        await self._repo.upsert_attachment(
            sha, str(path), len(result.content), url, self._clock.now_utc()
        )
        self.sha_by_link[url] = sha
        return result.content


class ProcessPoolExtractor:
    def __init__(self, executor: ProcessPoolExecutor) -> None:
        self._executor = executor

    async def __call__(
        self, data: bytes, allow_ocr: bool, high_priority: bool
    ) -> ExtractedDocument:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            self._executor, extract_in_worker, data, allow_ocr, high_priority
        )


class IndexAdapter:
    def __init__(
        self,
        clock: Clock,
        repo: ResearchRepository,
        embedder: Embedder,
        fetcher: AttachmentFetcher,
        cfg: ResearchConfig,
    ) -> None:
        self._clock = clock
        self._repo = repo
        self._embedder = embedder
        self._fetcher = fetcher
        self._cfg = cfg
        self._retriever = HybridRetriever(repo.pool, embedder, cfg.retrieval)

    async def index(self, entry: LedgerEntry, category: str, doc: ExtractedDocument) -> None:
        sha = self._fetcher.sha_by_link.get(entry.item.link)
        if sha is None or entry.symbol is None or entry.isin is None:
            return
        now = self._clock.now_utc()
        published = entry.item.published_at or entry.first_seen_at
        verdict = classify_filing(entry.item.subject, entry.item.description, doc.text)
        await self._repo.upsert_announcements(
            [
                AnnouncementRow(
                    entry.item.dedup_key, entry.item.source.value, entry.symbol, entry.isin,
                    published, entry.item.subject, entry.item.description, entry.item.link,
                    verdict.category.value, verdict.action.value,
                    verdict.veto_reason.value if verdict.veto_reason else None, sha,
                )
            ],
            now,
        )  # fmt: skip
        await self._repo.save_extraction(sha, doc, now)
        chunks = chunk_document(
            doc, symbol=entry.symbol, category=category, published=published.date(),
            cfg=self._cfg.chunking,
        )  # fmt: skip
        if not chunks:
            return
        vectors = await asyncio.to_thread(
            self._embedder.embed_documents, [c.content for c in chunks]
        )
        await self._repo.replace_chunks(sha, entry.symbol, published, category, chunks, vectors)

    async def context(self, symbol: str, query: str, now: datetime) -> list[str]:
        return [hit.content for hit in await self._retriever.search(symbol, query, now)]


class RegimeAdapter:
    def __init__(self, repo: ResearchRepository) -> None:
        self._repo = repo

    async def oi_history(self, until: date) -> list[IndexFuturesOI]:
        return await self._repo.participant_oi_history(until)

    async def cash_history(self, until: date) -> list[CashFlowDay]:
        return await self._repo.cash_flow_history(until)


class QuotesAdapter:
    def __init__(self, client: UpstoxDataClient) -> None:
        self._client = client

    async def __call__(self, instrument_keys: Sequence[str]) -> dict[str, PreOpenQuote]:
        return await self._client.quotes(instrument_keys)
