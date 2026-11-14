"""Cross-encoder scoring through fastembed (ONNX, CPU)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

DEFAULT_RERANKER = "Xenova/ms-marco-MiniLM-L-6-v2"


class FastembedCrossEncoder:
    """Loads the model lazily so importing this module never triggers a download."""

    def __init__(self, model_id: str = DEFAULT_RERANKER) -> None:
        self._model_id = model_id
        self._model: Any = None

    @property
    def model_id(self) -> str:
        return self._model_id

    def score(self, query: str, texts: Sequence[str]) -> list[float]:
        if not texts:
            return []
        if self._model is None:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            self._model = TextCrossEncoder(model_name=self._model_id)
        return [float(s) for s in self._model.rerank(query, list(texts))]
