"""Typed loader for ``config/retrieval.toml``."""

from __future__ import annotations

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PdfConfig(_Frozen):
    max_file_mb: float = 15
    max_pages: int = 60
    render_dpi: int = 300


class OcrConfig(_Frozen):
    engine: str = "rapidocr"
    min_chars_per_page: int = 50
    max_garbage_ratio: float = 0.20
    min_image_coverage_ratio: float = 0.70
    image_page_min_chars: int = 100
    max_ocr_pages: int = 3


class ChunkingConfig(_Frozen):
    intact_doc_max_tokens: int = 600
    target_chunk_tokens: int = 400
    max_chunk_tokens: int = 450
    overlap_tokens: int = 50


class EmbeddingConfig(_Frozen):
    model_name: str = "BAAI/bge-base-en-v1.5"
    dimensions: int = Field(768, gt=0)


class RetrievalConfig(_Frozen):
    filter_window_hours: int = 36
    rrf_k: int = 60
    dense_top_k: int = 20
    sparse_top_k: int = 20
    final_top_k: int = 8


class ResearchConfig(_Frozen):
    pdf: PdfConfig = PdfConfig()
    ocr: OcrConfig = OcrConfig()
    chunking: ChunkingConfig = ChunkingConfig()
    embeddings: EmbeddingConfig = EmbeddingConfig()
    retrieval: RetrievalConfig = RetrievalConfig()


def load_research_config(path: Path) -> ResearchConfig:
    return ResearchConfig.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
