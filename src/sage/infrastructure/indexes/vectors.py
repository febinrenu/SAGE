"""Exact cosine search over a NumPy matrix (a few thousand vectors: sub-millisecond)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from sage.application.ports import ScoredId


class NumpyVectorIndex:
    def __init__(self) -> None:
        self._ids: list[str] = []
        self._matrix: NDArray[np.float32] = np.zeros((0, 0), dtype=np.float32)

    def build(self, item_ids: Sequence[str], vectors: NDArray[np.float32]) -> None:
        if len(item_ids) != vectors.shape[0]:
            raise ValueError(f"{len(item_ids)} ids but {vectors.shape[0]} vectors")
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self._matrix = (vectors / norms).astype(np.float32)
        self._ids = list(item_ids)

    def search(self, vector: NDArray[np.float32], k: int) -> list[ScoredId]:
        if not self._ids:
            return []
        if vector.shape[-1] != self._matrix.shape[1]:
            raise ValueError("query dimension does not match the index")
        query = vector.astype(np.float32).ravel()
        norm = float(np.linalg.norm(query))
        if norm:
            query = query / norm
        scores = self._matrix @ query
        ranked = sorted(
            range(len(self._ids)), key=lambda i: (-round(float(scores[i]), 6), self._ids[i])
        )
        return [ScoredId(self._ids[i], float(scores[i])) for i in ranked[: max(k, 0)]]
