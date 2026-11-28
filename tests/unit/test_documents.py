from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from PIL import Image

from tradeassist.research.config import ChunkingConfig, load_research_config
from tradeassist.research.documents.chunking import chunk_document, count_tokens, is_heading
from tradeassist.research.documents.extract import (
    ExtractedDocument,
    ExtractionStatus,
    PageText,
    extract_pdf,
    table_to_markdown,
)
from tradeassist.research.documents.store import AttachmentStore, sha256_hex

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "pdfs"
ROOT = Path(__file__).resolve().parents[2]


class FakeOcr:
    name = "fake"

    def __init__(self) -> None:
        self.calls = 0

    def recognize(self, image: Image.Image) -> str:
        self.calls += 1
        return f"OCR TEXT page {self.calls} " + "word " * 30


def test_config_file_loads() -> None:
    cfg = load_research_config(ROOT / "config" / "retrieval.toml")
    assert (cfg.ocr.max_ocr_pages, cfg.embeddings.dimensions, cfg.retrieval.rrf_k) == (3, 768, 60)


def test_digital_pdf_text_and_no_ocr() -> None:
    ocr = FakeOcr()
    doc = extract_pdf((GOLDEN / "seamec_work_order.pdf").read_bytes(), ocr=ocr)
    assert doc.status is ExtractionStatus.OK
    assert doc.page_count == 2
    assert ocr.calls == 0
    assert "Adsun" in doc.text


def test_scanned_page_goes_to_ocr() -> None:
    ocr = FakeOcr()
    doc = extract_pdf((GOLDEN / "scanned_scrutinizer_p1.pdf").read_bytes(), ocr=ocr)
    assert doc.ocr_pages == (1,)
    assert doc.pages[0].ocr_used
    assert doc.status is ExtractionStatus.OK


def test_scanned_page_without_ocr_needs_ocr() -> None:
    doc = extract_pdf((GOLDEN / "scanned_scrutinizer_p1.pdf").read_bytes(), ocr=None)
    assert doc.status is ExtractionStatus.EMPTY_OCR_NEEDED


def test_ocr_page_cap() -> None:
    data = (GOLDEN / "scanned_scrutinizer_p1.pdf").read_bytes()
    doc = extract_pdf(data, ocr=FakeOcr(), allow_ocr=False)
    assert doc.ocr_pages == ()


@pytest.mark.parametrize("data", [b"", b"%PDF-1.7 truncated", b"<html>blocked</html>"])
def test_broken_pdfs_fail_cleanly(data: bytes) -> None:
    assert extract_pdf(data, ocr=None).status is ExtractionStatus.FAILED


def test_oversize_skipped_unless_high_priority() -> None:
    from tradeassist.research.config import PdfConfig

    data = (GOLDEN / "cgcl_outcome_bm.pdf").read_bytes()
    tiny = PdfConfig(max_file_mb=0.01)
    assert extract_pdf(data, ocr=None, pdf_cfg=tiny).status is ExtractionStatus.SKIPPED_TOO_LARGE
    assert (
        extract_pdf(data, ocr=None, pdf_cfg=tiny, high_priority=True).status is ExtractionStatus.OK
    )


def test_table_markdown() -> None:
    md = table_to_markdown([["Particulars", "Q2 FY27", None], ["Revenue", "1,234", "x|y"], []])
    assert md.splitlines() == [
        "| Particulars | Q2 FY27 |  |",
        "| --- | --- | --- |",
        "| Revenue | 1,234 | x/y |",
    ]


def test_store_is_content_addressed(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path)
    sha, path = store.put(b"%PDF data")
    assert sha == sha256_hex(b"%PDF data")
    assert path == tmp_path / sha[:2] / f"{sha}.pdf"
    assert store.put(b"%PDF data") == (sha, path)
    assert store.get(sha) == b"%PDF data"
    assert store.get("0" * 64) is None


def test_headings() -> None:
    assert is_heading("ANNEXURE A")
    assert is_heading("1. Details of the order")
    assert not is_heading("The Board approved the results, subject to audit,")


def test_short_filing_is_one_chunk() -> None:
    doc = ExtractedDocument(
        ExtractionStatus.OK, 1, (PageText(1, "Intimation of order of Rs 120 crore from NHAI."),)
    )
    chunks = chunk_document(
        doc, symbol="SEAMECLTD", category="ORDER_WIN", published=date(2026, 11, 28)
    )
    assert len(chunks) == 1
    assert chunks[0].content.startswith("[SEAMECLTD | ORDER_WIN | 2026-11-28 | FULL]")


def test_real_filing_chunks_stay_within_bounds() -> None:
    doc = extract_pdf((GOLDEN / "seamec_work_order.pdf").read_bytes(), ocr=None)
    chunks = chunk_document(
        doc, symbol="SEAMECLTD", category="ORDER_WIN", published=date(2026, 11, 28)
    )
    assert chunks
    assert all(c.token_count <= 450 + 30 for c in chunks)  # + prefix
    assert any("Adsun" in c.body for c in chunks)


def test_long_filing_chunks_respect_sizes_and_overlap() -> None:
    sentences = [f"Sentence number {i} explains the board decision in detail." for i in range(300)]
    table = "\n".join(
        ["| A | B |", "| --- | --- |"] + [f"| row {i} | {i * 7} |" for i in range(200)]
    )
    doc = ExtractedDocument(
        ExtractionStatus.OK,
        2,
        (
            PageText(1, "OUTCOME OF BOARD MEETING\n" + " ".join(sentences)),
            PageText(2, "", tables=(table,)),
        ),
    )
    cfg = ChunkingConfig()
    chunks = chunk_document(
        doc, symbol="X", category="RESULTS", published=date(2026, 11, 28), cfg=cfg
    )
    prose = [c for c in chunks if not c.is_table]
    tables = [c for c in chunks if c.is_table]
    assert len(prose) > 5
    assert len(tables) > 1
    assert all(count_tokens(c.body) <= cfg.target_chunk_tokens for c in prose)
    assert all(c.body.splitlines()[0] == "| A | B |" for c in tables)  # header repeated
    assert all(count_tokens(c.body) <= cfg.max_chunk_tokens for c in tables)
    assert prose[1].body.split(".")[0] in prose[0].body  # overlap carries context
    assert prose[0].section == "OUTCOME OF BOARD MEETING"
    assert [c.idx for c in chunks] == list(range(len(chunks)))
