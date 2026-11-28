"""Content-addressed PDF storage: ``<root>/<sha[:2]>/<sha>.pdf`` (never in Postgres)."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class AttachmentStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def path_for(self, sha: str) -> Path:
        return self._root / sha[:2] / f"{sha}.pdf"

    def put(self, data: bytes) -> tuple[str, Path]:
        """Store atomically; idempotent for identical content."""
        sha = sha256_hex(data)
        path = self.path_for(sha)
        if path.exists():
            return sha, path
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with tmp.open("wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        return sha, path

    def get(self, sha: str) -> bytes | None:
        path = self.path_for(sha)
        return path.read_bytes() if path.exists() else None
