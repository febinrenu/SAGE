"""Reciprocal Rank Fusion: combines rankings without calibrating their scores."""

from __future__ import annotations

from collections.abc import Sequence

from sage.application.ports import ScoredId


def reciprocal_rank_fusion(rankings: Sequence[Sequence[ScoredId]], k: int = 60) -> list[ScoredId]:
    """Fuse ranked lists. Score = sum over lists of 1 / (k + rank), rank starting at 1.

    Order is fully deterministic: score descending, then ``item_id`` ascending.
    """
    fused: dict[str, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            fused[item.item_id] = fused.get(item.item_id, 0.0) + 1.0 / (k + rank)
    ordered = sorted(fused.items(), key=lambda kv: (-round(kv[1], 12), kv[0]))
    return [ScoredId(item_id, score) for item_id, score in ordered]
