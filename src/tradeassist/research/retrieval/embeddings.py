"""Embedders: fastembed bge-base (production) and a deterministic hashing embedder (tests).

fastembed downloads the int8 ONNX model once (~0.2 GB, free) into its cache; that download
goes to Hugging Face via fastembed's own client, not through our HTTP allow-list (it is a
model artefact, not market data).
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Any, Protocol

_TOKEN = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    dimensions: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedder:
    def __init__(self, model_name: str = "BAAI/bge-base-en-v1.5", threads: int = 2) -> None:
        from fastembed import TextEmbedding  # research node only

        self._model: Any = TextEmbedding(model_name=model_name, threads=threads)
        self.dimensions = len(self.embed_query("probe"))

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [vec.tolist() for vec in self._model.embed(list(texts), batch_size=16)]

    def embed_query(self, text: str) -> list[float]:
        return [float(x) for x in next(iter(self._model.query_embed(text)))]


class HashingEmbedder:
    """Bag-of-words feature hashing, L2-normalised. Deterministic, no model, for tests."""

    def __init__(self, dimensions: int = 768) -> None:
        self.dimensions = dimensions

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dimensions
        for token in _TOKEN.findall(text.lower()):
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            vec[index] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


def to_vector_literal(vec: Sequence[float]) -> str:
    """pgvector text form, cast with ``::halfvec`` in SQL."""
    return "[" + ",".join(f"{x:.6g}" for x in vec) + "]"
