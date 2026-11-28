"""PDF -> per-page text and tables, with selective OCR (Phase 1.3, R1 §7).

* Triage with ``pypdfium2``: per-page character count, garbage/CID ratio, image coverage.
* Text and tables with ``pdfplumber`` (table regions are removed from the prose text so
  numbers are not duplicated; tables become Markdown).
* OCR (``rapidocr``) only for pages with < 50 chars, > 20 % garbage, or > 70 % image
  area with < 100 chars, and only for the first ``max_ocr_pages`` such pages.

Licences: all permissive (PyMuPDF is AGPL and excluded). ``docling`` is not used by
default: it needs PyTorch (~2 GB) and the target PC has 8 GB RAM; pdfplumber + OCR covers
the filings seen so far (see tests/golden/pdfs).
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol

import pdfplumber
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image

from tradeassist.research.config import OcrConfig, PdfConfig

EXTRACTOR_VERSION = "pdfplumber_rapidocr_v1"
_CID = re.compile(r"\(cid:\d+\)")


class ExtractionStatus(StrEnum):
    OK = "OK"
    EMPTY_OCR_NEEDED = "EMPTY_OCR_NEEDED"
    FAILED = "FAILED"
    SKIPPED_TOO_LARGE = "SKIPPED_TOO_LARGE"


class OcrEngine(Protocol):
    name: str

    def recognize(self, image: Image.Image) -> str: ...


class RapidOcrEngine:
    name = "rapidocr"

    def __init__(self) -> None:
        from rapidocr import RapidOCR  # heavy import, research node only

        self._engine: Any = RapidOCR()

    def recognize(self, image: Image.Image) -> str:
        import numpy as np

        result = self._engine(np.asarray(image.convert("RGB")))
        return "\n".join(result.txts or ())


class TesseractEngine:
    """Hindi/Devanagari fallback through the ``tesseract`` CLI (eng+hin) when installed."""

    name = "tesseract"

    def __init__(self, languages: str = "eng+hin") -> None:
        binary = shutil.which("tesseract")
        if binary is None:
            raise FileNotFoundError("tesseract is not installed")
        self._binary = binary
        self._languages = languages

    def recognize(self, image: Image.Image) -> str:
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        proc = subprocess.run(  # noqa: S603 - fixed binary path and arguments
            [self._binary, "stdin", "stdout", "-l", self._languages],
            input=buf.getvalue(),
            capture_output=True,
            timeout=120,
            check=True,
        )
        return proc.stdout.decode("utf-8", errors="replace")


@dataclass(frozen=True, slots=True)
class PageText:
    number: int  # 1-based
    text: str
    tables: tuple[str, ...] = ()  # Markdown
    ocr_used: bool = False

    @property
    def chars(self) -> int:
        return sum(1 for ch in self.text if not ch.isspace())


@dataclass(frozen=True, slots=True)
class ExtractedDocument:
    status: ExtractionStatus
    page_count: int = 0
    pages: tuple[PageText, ...] = ()
    error: str = ""
    ocr_pages: tuple[int, ...] = field(default_factory=tuple)

    @property
    def ocr_used(self) -> bool:
        return bool(self.ocr_pages)

    @property
    def text(self) -> str:
        return "\n\n".join(p.text for p in self.pages if p.text)

    @property
    def char_count(self) -> int:
        return sum(p.chars for p in self.pages)


@dataclass(frozen=True, slots=True)
class PageTriage:
    chars: int
    garbage_ratio: float
    image_coverage: float

    def needs_ocr(self, cfg: OcrConfig) -> bool:
        if self.chars < cfg.min_chars_per_page or self.garbage_ratio > cfg.max_garbage_ratio:
            return True
        return (
            self.image_coverage > cfg.min_image_coverage_ratio
            and self.chars < cfg.image_page_min_chars
        )


def triage_page(page: pdfium.PdfPage) -> PageTriage:
    text = page.get_textpage().get_text_range()
    visible = [ch for ch in text if not ch.isspace()]
    garbage = sum(1 for ch in visible if ch == "�") + 5 * len(_CID.findall(text))
    width, height = page.get_size()
    area = 0.0
    for obj in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=2):
        left, bottom, right, top = obj.get_bounds()
        area += max(0.0, right - left) * max(0.0, top - bottom)
    coverage = min(1.0, area / (width * height)) if width and height else 0.0
    return PageTriage(len(visible), garbage / max(1, len(visible)), coverage)


def table_to_markdown(rows: Sequence[Sequence[str | None]]) -> str:
    cleaned = [[" ".join((c or "").split()).replace("|", "/") for c in row] for row in rows if row]
    cleaned = [r for r in cleaned if any(r)]
    if not cleaned:
        return ""
    width = max(len(r) for r in cleaned)
    cleaned = [r + [""] * (width - len(r)) for r in cleaned]
    lines = ["| " + " | ".join(cleaned[0]) + " |", "|" + " --- |" * width]
    lines += ["| " + " | ".join(r) + " |" for r in cleaned[1:]]
    return "\n".join(lines)


def _plumber_page(page: Any) -> tuple[str, tuple[str, ...]]:
    tables = page.find_tables()
    prose = page
    for table in tables:
        prose = prose.outside_bbox(table.bbox)
    markdown = tuple(md for md in (table_to_markdown(t.extract()) for t in tables) if md)
    return prose.extract_text() or "", markdown


def extract_pdf(
    data: bytes,
    *,
    ocr: OcrEngine | None,
    pdf_cfg: PdfConfig | None = None,
    ocr_cfg: OcrConfig | None = None,
    high_priority: bool = False,
    allow_ocr: bool = True,
) -> ExtractedDocument:
    pdf_cfg = pdf_cfg or PdfConfig()
    ocr_cfg = ocr_cfg or OcrConfig()
    if len(data) > pdf_cfg.max_file_mb * 1024 * 1024 and not high_priority:
        return ExtractedDocument(ExtractionStatus.SKIPPED_TOO_LARGE, error=f"{len(data)} bytes")
    try:
        doc = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:  # encrypted, truncated or not a PDF
        return ExtractedDocument(ExtractionStatus.FAILED, error=str(exc))
    pages: list[PageText] = []
    ocr_pages: list[int] = []
    try:
        count = len(doc)
        with pdfplumber.open(io.BytesIO(data)) as plumber:
            for index in range(min(count, pdf_cfg.max_pages)):
                page = doc[index]
                triage = triage_page(page)
                if (
                    triage.needs_ocr(ocr_cfg)
                    and allow_ocr
                    and ocr is not None
                    and len(ocr_pages) < ocr_cfg.max_ocr_pages
                ):
                    image = page.render(scale=pdf_cfg.render_dpi / 72).to_pil()
                    pages.append(PageText(index + 1, ocr.recognize(image), ocr_used=True))
                    ocr_pages.append(index + 1)
                    continue
                text, tables = _plumber_page(plumber.pages[index])
                pages.append(PageText(index + 1, text, tables))
    except Exception as exc:  # malformed content streams etc.: degrade, never crash the run
        return ExtractedDocument(ExtractionStatus.FAILED, error=f"{type(exc).__name__}: {exc}")
    finally:
        doc.close()
    result = ExtractedDocument(ExtractionStatus.OK, count, tuple(pages), ocr_pages=tuple(ocr_pages))
    if result.char_count < ocr_cfg.min_chars_per_page:
        return ExtractedDocument(
            ExtractionStatus.EMPTY_OCR_NEEDED, count, tuple(pages), ocr_pages=tuple(ocr_pages)
        )
    return result


_WORKER_OCR: OcrEngine | None = None


def extract_in_worker(data: bytes, allow_ocr: bool, high_priority: bool) -> ExtractedDocument:
    """Top-level entry for ``ProcessPoolExecutor`` (one OCR engine per worker process)."""
    global _WORKER_OCR  # per-process cache
    if allow_ocr and _WORKER_OCR is None:
        _WORKER_OCR = RapidOcrEngine()
    return extract_pdf(data, ocr=_WORKER_OCR, allow_ocr=allow_ocr, high_priority=high_priority)
