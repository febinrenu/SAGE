"""Lazy retrieval service: builds the public index on first use and reports readiness.

It implements both the ``Retriever`` and ``ReadinessProbe`` ports. Building embeds the
indexed passages through a content-addressed cache, so only text not seen before reaches the
model. A failed build is remembered, reported by ``reasons_not_ready`` and retried the
next time someone asks, so a server started before ingestion recovers once the data exists.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Sequence

from sage.application.ports import (
    Embedder,
    PassageSource,
    Retriever,
    ScoredId,
)
from sage.application.retrieval.hybrid import HybridRetriever
from sage.application.retrieval.rerank import CrossEncoder, RerankingRetriever
from sage.infrastructure.indexes.bm25 import Bm25Index
from sage.infrastructure.indexes.vectors import NumpyVectorIndex

log = logging.getLogger("sage.retrieval")

Buildable = HybridRetriever | RerankingRetriever


class RetrievalService:
    def __init__(self, factory: Callable[[], Buildable]) -> None:
        self._factory = factory
        self._lock = threading.Lock()
        self._retriever: Buildable | None = None
        self._failure: str | None = None

    def _ensure_built(self) -> Buildable | None:
        with self._lock:
            if self._retriever is not None:
                return self._retriever
            try:
                candidate = self._factory()
                candidate.build()
            except Exception as exc:
                self._failure = f"retrieval index could not be built: {type(exc).__name__}"
                log.error("retrieval build failed", exc_info=True)
                return None
            if candidate.size == 0:
                self._failure = "no public passages are indexed; run ingestion first"
                return None
            self._failure = None
            self._retriever = candidate
            log.info(
                "retrieval index built",
                extra={"passages": candidate.size},
            )
            return candidate

    def rebuild(self) -> None:
        """Drop the index so the next use rebuilds it (after new ingestion)."""
        with self._lock:
            self._retriever = None

    def retrieve(self, query: str, expansion_terms: Sequence[str], k: int) -> list[ScoredId]:
        retriever = self._ensure_built()
        return retriever.retrieve(query, expansion_terms, k) if retriever else []

    def reasons_not_ready(self) -> tuple[str, ...]:
        if self._ensure_built() is not None:
            return ()
        return (self._failure or "retrieval index not built",)


def build_retrieval(
    source: PassageSource,
    embedder: Embedder,
    *,
    candidate_k: int,
    rrf_k: int,
    use_lexical: bool = True,
    use_dense: bool = True,
    cross_encoder: CrossEncoder | None = None,
    rerank_top: int = 30,
) -> RetrievalService:
    def factory() -> Buildable:
        hybrid = HybridRetriever(
            source,
            embedder,
            Bm25Index(),
            NumpyVectorIndex(),
            candidate_k=candidate_k,
            rrf_k=rrf_k,
            use_lexical=use_lexical,
            use_dense=use_dense,
        )
        if cross_encoder is None:
            return hybrid
        return RerankingRetriever(hybrid, source, cross_encoder, rerank_top=rerank_top)

    return RetrievalService(factory)


def as_retriever(service: RetrievalService) -> Retriever:
    return service
