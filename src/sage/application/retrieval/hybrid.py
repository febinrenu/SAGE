"""Hybrid candidate generation over PUBLIC passages: BM25 + dense, fused with RRF."""

from __future__ import annotations

from collections.abc import Sequence

from sage.application.ports import (
    Embedder,
    IndexedText,
    LexicalIndex,
    PassageSource,
    ScoredId,
    VectorIndex,
)

from .fusion import reciprocal_rank_fusion


class HybridRetriever:
    """Implements the ``Retriever`` port.

    The only passages it can ever return are those the ``PassageSource`` yields,
    and sources expose public, non-quarantined text only. That is the structural
    guarantee that internal material cannot enter a customer-facing evidence pack.
    """

    def __init__(
        self,
        source: PassageSource,
        embedder: Embedder,
        lexical: LexicalIndex,
        vectors: VectorIndex,
        *,
        candidate_k: int = 50,
        rrf_k: int = 60,
        use_lexical: bool = True,
        use_dense: bool = True,
    ) -> None:
        if not (use_lexical or use_dense):
            raise ValueError("at least one of lexical or dense retrieval must be enabled")
        self._source = source
        self._embedder = embedder
        self._lexical = lexical
        self._vectors = vectors
        self._candidate_k = candidate_k
        self._rrf_k = rrf_k
        self._use_lexical = use_lexical
        self._use_dense = use_dense
        self.size = 0

    def build(self) -> None:
        passages = sorted(self._source.iter_public_passages(), key=lambda p: p.passage_id)
        self.size = len(passages)
        if self._use_lexical:
            self._lexical.build([IndexedText(p.passage_id, p.indexable_text) for p in passages])
        if self._use_dense and passages:
            matrix = self._embedder.embed([p.indexable_text for p in passages])
            self._vectors.build([p.passage_id for p in passages], matrix)

    def retrieve(self, query: str, expansion_terms: Sequence[str], k: int) -> list[ScoredId]:
        text = " ".join([query, *expansion_terms]).strip()
        if not text or self.size == 0:
            return []
        rankings: list[list[ScoredId]] = []
        if self._use_lexical:
            rankings.append(self._lexical.search(text, self._candidate_k))
        if self._use_dense:
            vector = self._embedder.embed([text])[0]
            rankings.append(self._vectors.search(vector, self._candidate_k))
        return reciprocal_rank_fusion(rankings, self._rrf_k)[: max(k, 0)]
