"""JSONL cassettes so tests and CI replay recorded LLM replies (no live calls)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import orjson

from tradeassist.research.scoring.backends import (
    BackendReply,
    BackendUnavailableError,
    ScoringBackend,
)


def _key(provider: str, model: str, user: str) -> str:
    return hashlib.sha256(f"{provider}|{model}|{user}".encode()).hexdigest()


class RecordingBackend:
    """Wraps a live backend and appends every reply to a cassette file."""

    def __init__(self, inner: ScoringBackend, path: Path) -> None:
        self._inner = inner
        self._path = path
        self.provider = inner.provider
        self.model = inner.model

    async def complete(self, system: str, user: str, schema: dict[str, Any]) -> BackendReply:
        reply = await self._inner.complete(system, user, schema)
        record = {"key": _key(self.provider, self.model, user), "text": reply.text,
                  "in": reply.input_tokens, "out": reply.output_tokens}  # fmt: skip
        with self._path.open("ab") as fh:
            fh.write(orjson.dumps(record) + b"\n")
        return reply


class CassetteBackend:
    def __init__(self, path: Path, provider: str, model: str) -> None:
        self.provider = provider
        self.model = model
        self._replies: dict[str, BackendReply] = {}
        for line in path.read_bytes().splitlines():
            if line.strip():
                rec = orjson.loads(line)
                self._replies[rec["key"]] = BackendReply(rec["text"], rec["in"], rec["out"])

    async def complete(self, system: str, user: str, schema: dict[str, Any]) -> BackendReply:
        reply = self._replies.get(_key(self.provider, self.model, user))
        if reply is None:
            raise BackendUnavailableError(f"{self.provider}: no cassette entry for this prompt")
        return reply
