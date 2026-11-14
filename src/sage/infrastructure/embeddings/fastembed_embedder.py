"""CPU embeddings through fastembed (ONNX, no torch)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from numpy.typing import NDArray

DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"


class FastembedEmbedder:
    """Loads the model lazily so importing this module never triggers a download."""

    def __init__(self, model_id: str = DEFAULT_MODEL, *, dimension: int = 384) -> None:
        self._model_id = model_id
        self._dimension = dimension
        self._model: Any = None

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def dimension(self) -> int:
        return self._dimension

    def common_words(self) -> frozenset[str]:
        """Whole English words the model's tokenizer knows. A language signal, not corpus data."""
        self.embed(["warm up"])  # loads the model on first use
        vocabulary = self._model.model.tokenizer.get_vocab()
        return frozenset(
            word
            for word in vocabulary
            if word.isalpha() and not word.startswith("##") and not word.startswith("[")
        )

    def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
        if not texts:
            return np.zeros((0, self._dimension), dtype=np.float32)
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self._model_id)
        vectors: NDArray[np.float32] = np.asarray(
            list(self._model.embed(list(texts))), dtype=np.float32
        )
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return (vectors / norms).astype(np.float32)
