"""Reciprocal Rank Fusion (Cormack et al. 2009): score(d) = sum 1 / (k + rank)."""

from __future__ import annotations

from collections.abc import Hashable, Sequence


def reciprocal_rank_fusion[T: Hashable](
    rankings: Sequence[Sequence[T]], k: int = 60, top_k: int | None = None
) -> list[tuple[T, float]]:
    scores: dict[T, float] = {}
    first_seen: dict[T, int] = {}
    order = 0
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
            if item not in first_seen:
                first_seen[item] = order
                order += 1
    fused = sorted(scores.items(), key=lambda kv: (-kv[1], first_seen[kv[0]]))
    return fused if top_k is None else fused[:top_k]
