"""The optional cross-encoder rerank."""

from __future__ import annotations

from collections.abc import Sequence

from sage.application.retrieval.hybrid import HybridRetriever
from sage.application.retrieval.rerank import RerankingRetriever
from sage.bootstrap.retrieval import build_retrieval
from sage.infrastructure.indexes.bm25 import Bm25Index
from sage.infrastructure.indexes.vectors import NumpyVectorIndex
from tests.unit.retrieval.test_retrieval import CORPUS, HashEmbedder, Source


class KeywordEncoder:
    """Scores a passage by how often a chosen word appears: deterministic and inspectable."""

    model_id = "keyword"

    def __init__(self, word: str) -> None:
        self.word = word
        self.calls: list[tuple[str, int]] = []

    def score(self, query: str, texts: Sequence[str]) -> list[float]:
        self.calls.append((query, len(texts)))
        return [float(t.lower().count(self.word)) for t in texts]


def make(encoder: KeywordEncoder, rerank_top: int = 30) -> RerankingRetriever:
    source = Source(CORPUS)
    hybrid = HybridRetriever(source, HashEmbedder(), Bm25Index(), NumpyVectorIndex())
    reranking = RerankingRetriever(hybrid, source, encoder, rerank_top=rerank_top)
    reranking.build()
    return reranking


def test_the_encoder_reorders_the_hybrid_candidates() -> None:
    plain = HybridRetriever(Source(CORPUS), HashEmbedder(), Bm25Index(), NumpyVectorIndex())
    plain.build()
    query = "gadgets endpoint widgets shipping"
    base_order = [h.item_id for h in plain.retrieve(query, [], 4)]
    reranked = [h.item_id for h in make(KeywordEncoder("gizmo")).retrieve(query, [], 4)]
    assert reranked[0] == "c#p001"  # the only passage mentioning the encoder's keyword
    assert set(reranked) == set(base_order)  # same passages, different order


def test_rerank_never_adds_passages_the_base_did_not_return() -> None:
    reranking = make(KeywordEncoder("widgets"))
    base_ids = {h.item_id for h in reranking._base.retrieve("shipping", [], 30)}
    assert {h.item_id for h in reranking.retrieve("shipping", [], 10)} <= base_ids


def test_only_the_top_candidates_are_scored_and_the_tail_keeps_its_order() -> None:
    encoder = KeywordEncoder("gizmo")
    reranking = make(encoder, rerank_top=2)
    base = [h.item_id for h in reranking._base.retrieve("widgets gadgets gizmo", [], 4)]
    out = [h.item_id for h in reranking.retrieve("widgets gadgets gizmo", [], 4)]
    assert encoder.calls[-1][1] == 2
    assert out[2:] == base[2:]


def test_ties_break_by_passage_id_so_ordering_is_deterministic() -> None:
    first = [h.item_id for h in make(KeywordEncoder("zzz")).retrieve("widgets gadgets", [], 4)]
    second = [h.item_id for h in make(KeywordEncoder("zzz")).retrieve("widgets gadgets", [], 4)]
    assert first == second == sorted(first)


def test_empty_and_single_candidate_queries_skip_the_encoder() -> None:
    encoder = KeywordEncoder("widgets")
    reranking = make(encoder)
    assert reranking.retrieve("   ", [], 3) == []
    assert encoder.calls == []


def test_the_service_builds_a_reranking_retriever_when_given_an_encoder() -> None:
    service = build_retrieval(
        Source(CORPUS),
        HashEmbedder(),
        candidate_k=10,
        rrf_k=60,
        cross_encoder=KeywordEncoder("gizmo"),
    )
    assert service.reasons_not_ready() == ()
    assert service.retrieve("gadgets gizmo", [], 3)[0].item_id == "c#p001"
