"""Content-addressed embedding cache: unchanged text is never embedded twice."""

from __future__ import annotations

import base64
import hashlib
from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from sage.application.ports import ContentCache, Embedder

NAMESPACE = "embedding"


class CachedEmbedder:
    def __init__(self, inner: Embedder, cache: ContentCache) -> None:
        self._inner = inner
        self._cache = cache
        self.calls = 0  # number of texts actually sent to the inner embedder

    @property
    def model_id(self) -> str:
        return self._inner.model_id

    @property
    def dimension(self) -> int:
        return self._inner.dimension

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self._inner.model_id}\0{text}".encode()).hexdigest()

    def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
        rows: list[NDArray[np.float32] | None] = []
        missing: list[int] = []
        for position, text in enumerate(texts):
            hit = self._cache.get(NAMESPACE, self._key(text))
            if hit is None:
                rows.append(None)
                missing.append(position)
            else:
                rows.append(np.frombuffer(base64.b64decode(hit), dtype=np.float32))
        if missing:
            fresh = self._inner.embed([texts[i] for i in missing])
            self.calls += len(missing)
            for row, vector in zip(missing, fresh, strict=True):
                rows[row] = vector
                self._cache.put(
                    NAMESPACE,
                    self._key(texts[row]),
                    base64.b64encode(vector.astype(np.float32).tobytes()).decode("ascii"),
                )
        if not rows:
            return np.zeros((0, self.dimension), dtype=np.float32)
        return np.stack([r for r in rows if r is not None]).astype(np.float32)
