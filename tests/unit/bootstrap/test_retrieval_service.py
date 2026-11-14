"""RetrievalService: lazy build, readiness reasons, recovery and rebuild."""

from __future__ import annotations

from collections.abc import Iterable

from sage.application.ports import PublicPassage
from sage.application.retrieval.hybrid import HybridRetriever
from sage.bootstrap.retrieval import RetrievalService
from sage.infrastructure.indexes.bm25 import Bm25Index
from sage.infrastructure.indexes.vectors import NumpyVectorIndex
from tests.unit.retrieval.test_retrieval import CORPUS, HashEmbedder


class MutableSource:
    def __init__(self, passages: list[PublicPassage]) -> None:
        self.passages = passages
        self.reads = 0

    def iter_public_passages(self) -> Iterable[PublicPassage]:
        self.reads += 1
        return list(self.passages)


def service_for(source: MutableSource) -> RetrievalService:
    return RetrievalService(
        lambda: HybridRetriever(source, HashEmbedder(), Bm25Index(), NumpyVectorIndex())
    )


def test_index_is_built_lazily_once() -> None:
    source = MutableSource(CORPUS)
    service = service_for(source)
    assert source.reads == 0
    assert service.reasons_not_ready() == ()
    assert service.retrieve("gadgets endpoint", [], 2)[0].item_id == "b#p001"
    assert source.reads == 1


def test_an_empty_index_is_reported_and_recovers_once_data_exists() -> None:
    source = MutableSource([])
    service = service_for(source)
    (reason,) = service.reasons_not_ready()
    assert "run ingestion" in reason
    assert service.retrieve("anything", [], 3) == []
    source.passages = CORPUS
    assert service.reasons_not_ready() == ()
    assert service.retrieve("widgets", [], 3)


def test_a_failing_build_is_a_readiness_reason_not_a_crash() -> None:
    def broken() -> HybridRetriever:
        raise RuntimeError("database is down")

    service = RetrievalService(broken)
    (reason,) = service.reasons_not_ready()
    assert reason == "retrieval index could not be built: RuntimeError"
    assert "database is down" not in reason
    assert service.retrieve("q", [], 3) == []


def test_rebuild_picks_up_new_passages() -> None:
    source = MutableSource(CORPUS[:1])
    service = service_for(source)
    before = {h.item_id for h in service.retrieve("gadgets", [], 5)}
    assert before == {"a#p001"}  # the only indexed passage
    source.passages = CORPUS
    assert {h.item_id for h in service.retrieve("gadgets", [], 5)} == before  # not yet rebuilt
    service.rebuild()
    assert service.retrieve("gadgets", [], 5)[0].item_id == "b#p001"
