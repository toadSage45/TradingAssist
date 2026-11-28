"""Hybrid retrieval over one symbol's recent filings (Phase 1.3).

The ``(symbol, published_at)`` filter leaves 10-60 chunks, so both legs are exact: dense
cosine distance on ``halfvec(768)`` and Postgres full-text (``simple`` || ``english``)
ranked with ``ts_rank_cd``; fused with RRF (k=60) to the top 8.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta

import asyncpg

from tradeassist.research.config import RetrievalConfig
from tradeassist.research.retrieval.embeddings import Embedder, to_vector_literal
from tradeassist.research.retrieval.fusion import reciprocal_rank_fusion

_DENSE = """
SELECT id, content, attachment_sha256 FROM document_chunks
WHERE symbol = $1 AND published_at >= $2
ORDER BY embedding <=> $3::halfvec LIMIT $4
"""
_SPARSE = """
SELECT c.id, c.content, c.attachment_sha256 FROM document_chunks c,
     (SELECT websearch_to_tsquery('english', $3) || websearch_to_tsquery('simple', $3) AS q) w
WHERE c.symbol = $1 AND c.published_at >= $2 AND c.tsv @@ w.q
ORDER BY ts_rank_cd(c.tsv, w.q) DESC LIMIT $4
"""


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    chunk_id: str
    content: str
    attachment_sha256: str
    score: float


class HybridRetriever:
    def __init__(
        self, pool: asyncpg.Pool, embedder: Embedder, cfg: RetrievalConfig | None = None
    ) -> None:
        self._pool = pool
        self._embedder = embedder
        self._cfg = cfg or RetrievalConfig()

    async def search(self, symbol: str, query: str, now: datetime) -> list[RetrievedChunk]:
        since = now - timedelta(hours=self._cfg.filter_window_hours)
        vector = await asyncio.to_thread(self._embedder.embed_query, query)
        dense = await self._pool.fetch(
            _DENSE, symbol, since, to_vector_literal(vector), self._cfg.dense_top_k
        )
        sparse = await self._pool.fetch(_SPARSE, symbol, since, query, self._cfg.sparse_top_k)
        rows = {str(r["id"]): r for r in (*dense, *sparse)}
        fused = reciprocal_rank_fusion(
            [[str(r["id"]) for r in dense], [str(r["id"]) for r in sparse]],
            k=self._cfg.rrf_k,
            top_k=self._cfg.final_top_k,
        )
        return [
            RetrievedChunk(cid, rows[cid]["content"], rows[cid]["attachment_sha256"], score)
            for cid, score in fused
        ]
