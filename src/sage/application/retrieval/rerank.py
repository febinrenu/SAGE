"""Optional cross-encoder rerank over the hybrid candidates.

A cross-encoder reads the query and a passage together, which is slower than comparing
precomputed vectors but usually orders a short candidate list better. It is kept behind a
switch because the retrieval ablation decides whether it earns its latency.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from sage.application.ports import PassageSource, ScoredId

from .hybrid import HybridRetriever


class CrossEncoder(Protocol):
    @property
    def model_id(self) -> str: ...

    def score(self, query: str, texts: Sequence[str]) -> list[float]:
        """One relevance score per text, higher is better."""
        ...


class RerankingRetriever:
    """Hybrid candidates first, then the top ``rerank_top`` reordered by the cross-encoder.

    Candidates beyond ``rerank_top`` keep their fused order after the reranked ones, so the
    wrapper can only reorder what the base retriever already found: it adds no passages and
    therefore cannot widen what a customer may see.
    """

    def __init__(
        self,
        base: HybridRetriever,
        source: PassageSource,
        encoder: CrossEncoder,
        *,
        rerank_top: int = 30,
    ) -> None:
        self._base = base
        self._source = source
        self._encoder = encoder
        self._rerank_top = rerank_top
        self._texts: dict[str, str] = {}

    @property
    def size(self) -> int:
        return self._base.size

    def build(self) -> None:
        self._base.build()
        self._texts = {p.passage_id: p.indexable_text for p in self._source.iter_public_passages()}

    def retrieve(self, query: str, expansion_terms: Sequence[str], k: int) -> list[ScoredId]:
        text = " ".join([query, *expansion_terms]).strip()
        candidates = self._base.retrieve(query, expansion_terms, max(k, self._rerank_top))
        head, tail = candidates[: self._rerank_top], candidates[self._rerank_top :]
        if not text or len(head) < 2:
            return candidates[: max(k, 0)]
        scores = self._encoder.score(text, [self._texts[c.item_id] for c in head])
        order = sorted(zip(head, scores, strict=True), key=lambda pair: (-pair[1], pair[0].item_id))
        reranked = [ScoredId(c.item_id, float(s)) for c, s in order]
        return [*reranked, *tail][: max(k, 0)]
