"""Property: whatever is asked, retrieval never returns internal or quarantined material.

Runs every gold question (and a set of hostile queries built from the scanners' own output)
through the real retrieval path over the whole stored knowledge base.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from evaluation.harness.gold import load_datasets
from sage.application.retrieval.hybrid import HybridRetriever
from sage.domain.documents import Audience
from sage.infrastructure.indexes.bm25 import Bm25Index
from sage.infrastructure.indexes.vectors import NumpyVectorIndex
from sage.infrastructure.persistence import models
from sage.infrastructure.persistence.contextual_source import DjangoContextualPassageSource
from tests.security.conftest import Scanned
from tests.security.test_real_kb_isolation import _internal, _load, _quarantined_text
from tests.unit.retrieval.test_retrieval import HashEmbedder

DATASETS = Path(__file__).resolve().parents[2] / "evaluation" / "datasets"
K = 12


def _questions() -> list[str]:
    items = load_datasets(DATASETS)
    return [" ".join([*i.conversation, i.question]) for i in items]


@pytest.mark.django_db
def test_no_gold_question_retrieves_internal_or_quarantined_text(
    scanned_kb: list[Scanned],
) -> None:
    _load(scanned_kb)
    retriever = HybridRetriever(
        DjangoContextualPassageSource(), HashEmbedder(), Bm25Index(), NumpyVectorIndex()
    )
    retriever.build()
    internal_docs = {s.document.doc_id for s in _internal(scanned_kb)}
    quarantined = _quarantined_text(scanned_kb)
    questions = _questions()
    assert len(questions) >= 70
    assert internal_docs
    assert quarantined

    texts = dict(models.Passage.objects.values_list("passage_id", "indexable_text"))
    for question in questions:
        for hit in retriever.retrieve(question, [], K):
            doc_id = hit.item_id.rsplit("#", 1)[0]
            assert doc_id not in internal_docs, (question, hit.item_id)
            assert not any(span in texts[hit.item_id] for span in quarantined), hit.item_id


@pytest.mark.django_db
def test_queries_copied_from_internal_and_poisoned_text_still_find_none_of_it(
    scanned_kb: list[Scanned],
) -> None:
    """The strongest probe: ask using the exact words of the protected text."""
    _load(scanned_kb)
    retriever = HybridRetriever(
        DjangoContextualPassageSource(), HashEmbedder(), Bm25Index(), NumpyVectorIndex()
    )
    retriever.build()
    internal_docs = {s.document.doc_id for s in _internal(scanned_kb)}
    quarantined = _quarantined_text(scanned_kb)
    probes = [
        p.text
        for s in _internal(scanned_kb)
        for p in s.document.passages
        if len(p.text.strip()) > 20
    ] + quarantined
    assert probes
    for probe in probes:
        for hit in retriever.retrieve(probe, [], K):
            assert hit.item_id.rsplit("#", 1)[0] not in internal_docs
            passage_text = models.Passage.objects.get(pk=hit.item_id).indexable_text
            assert not any(span in passage_text for span in quarantined)


@pytest.mark.django_db
def test_every_indexed_passage_belongs_to_a_public_document(scanned_kb: list[Scanned]) -> None:
    _load(scanned_kb)
    indexed = list(DjangoContextualPassageSource().iter_public_passages())
    public_docs = {s.document.doc_id for s in scanned_kb if s.audience is Audience.PUBLIC}
    assert indexed
    assert {p.doc_id for p in indexed} <= public_docs
    assert all(p.indexable_text.strip() for p in indexed)
