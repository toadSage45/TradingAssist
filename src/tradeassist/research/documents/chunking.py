"""Heading-aware chunking for filings (Phase 1.3, R1 §7).

* Filings of <= 600 tokens stay whole (most Reg 30 disclosures).
* Longer ones: split into sections at heading lines, then pack sentences into ~400-token
  chunks with a 50-token overlap. Tables are never split mid-row; a table over 450 tokens
  is split into row groups that each repeat the header rows.
* Every chunk is prefixed ``[SYMBOL | CATEGORY | YYYY-MM-DD | SECTION]`` for both the
  embedder and the full-text index.

Token counts are an approximation (words + punctuation), close enough to bge's WordPiece
count for sizing; the embedder truncates at 512 anyway.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from tradeassist.research.config import ChunkingConfig
from tradeassist.research.documents.extract import ExtractedDocument

CHUNKER_VERSION = "heading_v1"
_TOKEN = re.compile(r"\w+|[^\w\s]")
_SENTENCE = re.compile(r"(?<=[.;:!?])\s+(?=[A-Z0-9(\"'])|\n{2,}")
_HEADING = re.compile(
    r"^(?:\d{1,2}(?:\.\d{1,2})*[.)]?\s+[A-Z]|[A-Z][.)]\s+[A-Z]|(?:ANNEXURE|SCHEDULE|ITEM|PART|"
    r"NOTE|SECTION)\b)",
    re.IGNORECASE,
)


def count_tokens(text: str) -> int:
    return len(_TOKEN.findall(text))


def is_heading(line: str) -> bool:
    stripped = line.strip()
    if not 3 <= len(stripped) <= 90 or stripped.endswith((",", ";")):
        return False
    letters = [c for c in stripped if c.isalpha()]
    if len(letters) >= 4 and all(c.isupper() for c in letters) and len(stripped.split()) <= 12:
        return True
    return bool(_HEADING.match(stripped)) and len(stripped.split()) <= 12


@dataclass(frozen=True, slots=True)
class Block:
    section: str
    text: str
    page: int
    is_table: bool
    ocr_used: bool


@dataclass(frozen=True, slots=True)
class Chunk:
    idx: int
    content: str  # prefixed, what gets embedded and indexed
    body: str
    section: str
    page_start: int
    page_end: int
    is_table: bool
    ocr_used: bool
    token_count: int


def _blocks(doc: ExtractedDocument) -> list[Block]:
    blocks: list[Block] = []
    section = "BODY"
    for page in doc.pages:
        segments: list[tuple[str, list[str]]] = [(section, [])]
        for line in page.text.splitlines():
            if is_heading(line):
                section = " ".join(line.split())[:80]
                segments.append((section, []))
            segments[-1][1].append(line)
        for name, lines in segments:
            text = "\n".join(lines).strip()
            if text:
                blocks.append(Block(name, text, page.number, False, page.ocr_used))
        blocks.extend(Block(section, table, page.number, True, False) for table in page.tables)
    return blocks


def _split_table(table: str, max_tokens: int) -> list[str]:
    lines = table.splitlines()
    header, rows = lines[:2], lines[2:]
    groups: list[str] = []
    current: list[str] = []
    budget = max_tokens - count_tokens("\n".join(header))
    used = 0
    for row in rows:
        cost = count_tokens(row)
        if current and used + cost > budget:
            groups.append("\n".join(header + current))
            current, used = [], 0
        current.append(row)
        used += cost
    if current or not groups:
        groups.append("\n".join(header + current))
    return groups


def _split_prose(text: str, target: int, overlap: int) -> list[str]:
    sentences = [s.strip() for s in _SENTENCE.split(text) if s and s.strip()]
    pieces: list[str] = []
    for sentence in sentences:  # a single over-long sentence is cut by words
        words = sentence.split()
        while count_tokens(" ".join(words)) > target:
            cut = max(1, len(words) * target // max(1, count_tokens(" ".join(words))))
            pieces.append(" ".join(words[:cut]))
            words = words[cut:]
        if words:
            pieces.append(" ".join(words))
    chunks: list[str] = []
    current: list[str] = []
    for piece in pieces:
        if current and count_tokens(" ".join([*current, piece])) > target:
            chunks.append(" ".join(current))
            tail: list[str] = []
            for prev in reversed(current):  # carry ~overlap tokens of context forward
                if count_tokens(" ".join([prev, *tail])) > overlap:
                    break
                tail.insert(0, prev)
            current = tail
        current.append(piece)
    if current:
        chunks.append(" ".join(current))
    return chunks


def chunk_document(
    doc: ExtractedDocument,
    *,
    symbol: str,
    category: str,
    published: date,
    cfg: ChunkingConfig | None = None,
) -> list[Chunk]:
    cfg = cfg or ChunkingConfig()
    blocks = _blocks(doc)
    if not blocks:
        return []

    def prefix(section: str) -> str:
        return f"[{symbol} | {category} | {published.isoformat()} | {section}]"

    out: list[Chunk] = []

    def emit(body: str, section: str, start: int, end: int, table: bool, ocr: bool) -> None:
        content = f"{prefix(section)}\n{body}"
        out.append(
            Chunk(len(out), content, body, section, start, end, table, ocr, count_tokens(content))
        )

    whole = "\n\n".join(b.text for b in blocks)
    if count_tokens(whole) <= cfg.intact_doc_max_tokens:
        emit(whole, "FULL", blocks[0].page, blocks[-1].page, False, any(b.ocr_used for b in blocks))
        return out
    for block in blocks:
        if block.is_table:
            parts = (
                [block.text]
                if count_tokens(block.text) <= cfg.max_chunk_tokens
                else _split_table(block.text, cfg.max_chunk_tokens)
            )
        else:
            parts = _split_prose(block.text, cfg.target_chunk_tokens, cfg.overlap_tokens)
        for part in parts:
            emit(part, block.section, block.page, block.page, block.is_table, block.ocr_used)
    return out
