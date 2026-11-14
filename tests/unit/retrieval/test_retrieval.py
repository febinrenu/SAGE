from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence

import numpy as np
import pytest
from numpy.typing import NDArray

from sage.application.ports import IndexedText, PublicPassage, ScoredId
from sage.application.retrieval.fusion import reciprocal_rank_fusion
from sage.application.retrieval.hybrid import HybridRetriever
from sage.infrastructure.embeddings.cached import CachedEmbedder
from sage.infrastructure.indexes.bm25 import Bm25Index, tokenize
from sage.infrastructure.indexes.vectors import NumpyVectorIndex

DIM = 64


class HashEmbedder:
    """Deterministic bag-of-words embedder for tests (no model download)."""

    model_id = "hash-bow"
    dimension = DIM

    def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
        out = np.zeros((len(texts), DIM), dtype=np.float32)
        for row, text in enumerate(texts):
            for token in tokenize(text):
                bucket = int(hashlib.md5(token.encode()).hexdigest(), 16) % DIM  # noqa: S324
                out[row, bucket] += 1.0
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return (out / norms).astype(np.float32)


class DictCache:
    def __init__(self) -> None:
        self.store: dict[tuple[str, str], str] = {}

    def get(self, namespace: str, key: str) -> str | None:
        return self.store.get((namespace, key))

    def put(self, namespace: str, key: str, value: str) -> None:
        self.store[(namespace, key)] = value


class Source:
    def __init__(self, passages: list[PublicPassage]) -> None:
        self.passages = passages

    def iter_public_passages(self) -> Iterable[PublicPassage]:
        return iter(self.passages)


CORPUS = [
    PublicPassage("a#p001", "a", "Widgets ship within 3 days of the order."),
    PublicPassage("b#p001", "b", "The /v9/gadgets endpoint returns a list of gadgets."),
    PublicPassage("c#p001", "c", "Gizmo repairs are free during the warranty period."),
    PublicPassage("d#p001", "d", "Shipping widgets abroad takes about 10 days."),
]


def test_tokenize_folds_plurals_but_not_identifiers() -> None:
    assert tokenize("retries payouts status address 4242s") == [
        "retry",
        "payout",
        "status",
        "address",
        "4242s",
    ]


def test_stop_words_are_dropped_but_country_codes_and_negations_survive() -> None:
    assert tokenize("How do I change the plan") == ["change", "plan"]
    assert tokenize("payouts in the EU, the UK and the US") == ["payout", "eu", "uk", "us"]
    assert tokenize("it is not available") == ["it", "not", "available"]


def test_a_query_of_only_stop_words_matches_nothing() -> None:
    index = Bm25Index()
    index.build([IndexedText("a", "the plan is here")])
    assert tokenize("what is the") == []
    assert index.search("what is the", 3) == []


def test_tokenize_keeps_identifiers_and_parts() -> None:
    tokens = tokenize("Call /v9/gadgets with HTTP-Header 4242")
    assert "v9/gadgets" in tokens
    assert {"v9", "gadget", "http", "header", "4242"} <= set(tokens)


def test_bm25_ranks_relevant_first_and_ignores_unknown_terms() -> None:
    index = Bm25Index()
    index.build([IndexedText(p.passage_id, p.indexable_text) for p in CORPUS])
    hits = index.search("gadgets endpoint", 3)
    assert hits[0].item_id == "b#p001"
    assert index.search("zzzz", 3) == []


def test_bm25_ties_break_by_id_and_are_stable() -> None:
    index = Bm25Index()
    index.build(
        [
            IndexedText("z", "same words"),
            IndexedText("m", "same words"),
            IndexedText("a", "same words"),
        ]
    )
    assert [h.item_id for h in index.search("same words", 3)] == ["a", "m", "z"]
    assert index.search("same words", 3) == index.search("same words", 3)


def test_bm25_empty_index_and_zero_k() -> None:
    index = Bm25Index()
    index.build([])
    assert index.search("anything", 5) == []
    index.build([IndexedText("a", "x")])
    assert index.search("x", 0) == []


def test_vector_index_cosine_order_and_tie_break() -> None:
    index = NumpyVectorIndex()
    vectors = np.array([[1, 0], [0, 1], [1, 0]], dtype=np.float32)
    index.build(["b", "c", "a"], vectors)
    hits = index.search(np.array([1, 0], dtype=np.float32), 3)
    assert [h.item_id for h in hits] == ["a", "b", "c"]
    assert hits[0].score == pytest.approx(1.0)


def test_vector_index_validates_shapes() -> None:
    index = NumpyVectorIndex()
    with pytest.raises(ValueError, match="ids but"):
        index.build(["a"], np.zeros((2, 2), dtype=np.float32))
    index.build(["a"], np.ones((1, 2), dtype=np.float32))
    with pytest.raises(ValueError, match="dimension"):
        index.search(np.ones(3, dtype=np.float32), 1)
    assert NumpyVectorIndex().search(np.ones(2, dtype=np.float32), 1) == []


def test_rrf_rewards_agreement_and_is_deterministic() -> None:
    first = [ScoredId("x", 9), ScoredId("y", 5), ScoredId("z", 1)]
    second = [ScoredId("y", 0.9), ScoredId("x", 0.5), ScoredId("w", 0.1)]
    fused = reciprocal_rank_fusion([first, second])
    assert [f.item_id for f in fused] == ["x", "y", "w", "z"]  # x/y tie -> id asc, then w before z
    assert fused == reciprocal_rank_fusion([first, second])


def test_rrf_empty() -> None:
    assert reciprocal_rank_fusion([]) == []


def make_retriever(*, use_lexical: bool = True, use_dense: bool = True) -> HybridRetriever:
    retriever = HybridRetriever(
        Source(CORPUS),
        HashEmbedder(),
        Bm25Index(),
        NumpyVectorIndex(),
        use_lexical=use_lexical,
        use_dense=use_dense,
    )
    retriever.build()
    return retriever


def test_hybrid_returns_relevant_passage_first() -> None:
    hits = make_retriever().retrieve("how long do widget orders take to ship", [], 3)
    assert {h.item_id for h in hits[:2]} == {"a#p001", "d#p001"}


def test_hybrid_expansion_terms_widen_the_query() -> None:
    plain = make_retriever(use_dense=False).retrieve("repairs", [], 4)
    expanded = make_retriever(use_dense=False).retrieve("repairs", ["gadgets"], 4)
    assert "b#p001" not in {h.item_id for h in plain}
    assert "b#p001" in {h.item_id for h in expanded}


def test_hybrid_only_ever_returns_source_passages() -> None:
    retriever = make_retriever()
    allowed = {p.passage_id for p in CORPUS}
    for query in ("widgets", "internal escalation notes", "gadgets endpoint"):
        assert {h.item_id for h in retriever.retrieve(query, [], 10)} <= allowed


def test_hybrid_order_is_stable_across_builds() -> None:
    one = make_retriever().retrieve("widgets shipping", [], 4)
    two = make_retriever().retrieve("widgets shipping", [], 4)
    assert one == two


def test_hybrid_empty_cases_and_config_guard() -> None:
    assert make_retriever().retrieve("   ", [], 3) == []
    empty = HybridRetriever(Source([]), HashEmbedder(), Bm25Index(), NumpyVectorIndex())
    empty.build()
    assert empty.retrieve("anything", [], 3) == []
    with pytest.raises(ValueError, match="at least one"):
        make_retriever(use_lexical=False, use_dense=False)


def test_cached_embedder_embeds_each_text_once() -> None:
    cache = DictCache()
    cached = CachedEmbedder(HashEmbedder(), cache)
    first = cached.embed(["alpha beta", "gamma"])
    assert cached.calls == 2
    second = cached.embed(["gamma", "alpha beta", "delta"])
    assert cached.calls == 3
    np.testing.assert_allclose(second[1], first[0])
    np.testing.assert_allclose(second[0], first[1])
    assert cached.embed([]).shape == (0, DIM)
