"""The default container retrieves from the database, public passages only."""

from __future__ import annotations

import pytest
from django.conf import settings
from django.test import Client

from sage.application.retrieval.hybrid import HybridRetriever
from sage.bootstrap.container import Container, build_container, set_container
from sage.bootstrap.retrieval import RetrievalService
from sage.infrastructure.indexes.bm25 import Bm25Index
from sage.infrastructure.indexes.vectors import NumpyVectorIndex
from sage.infrastructure.persistence import models
from sage.infrastructure.persistence.contextual_source import DjangoContextualPassageSource
from tests.unit.retrieval.test_retrieval import HashEmbedder


def _doc(doc_id: str, audience: str = "public") -> models.Document:
    return models.Document.objects.create(
        doc_id=doc_id,
        title=doc_id,
        format="md",
        content_hash="h",
        raw_text="t",
        canonical_text="t",
        audience=audience,
    )


def _passage(doc: models.Document, text: str) -> models.Passage:
    return models.Passage.objects.create(
        passage_id=f"{doc.doc_id}#p000",
        document=doc,
        ordinal=0,
        kind="paragraph",
        text=text,
        indexable_text=text,
        char_start=0,
        char_end=len(text),
        content_hash="h",
    )


@pytest.fixture
def stored_corpus() -> None:
    public, internal = _doc("pub.md"), _doc("int.txt", audience="internal")
    _passage(public, "Gadgets are listed at the gadgets endpoint.")
    _passage(internal, "Secret goodwill ceiling for gadgets is high.")


def _with_test_embedder(container: Container) -> RetrievalService:
    """The wiring is real; only the embedding model is swapped so no download is needed."""
    service = container.retriever
    assert isinstance(service, RetrievalService)
    source = DjangoContextualPassageSource()
    service._factory = lambda: HybridRetriever(
        source,
        HashEmbedder(),
        Bm25Index(),
        NumpyVectorIndex(),
    )
    return service


@pytest.mark.django_db
def test_container_wires_one_service_as_retriever_and_readiness() -> None:
    container = build_container(settings.SAGE_CONFIG_PATH)
    assert isinstance(container.retriever, RetrievalService)
    assert container.readiness is container.retriever
    assert container.embedder is not None


@pytest.mark.django_db
@pytest.mark.usefixtures("stored_corpus")
def test_container_retriever_returns_public_passages_only() -> None:
    service = _with_test_embedder(build_container(settings.SAGE_CONFIG_PATH))
    hits = service.retrieve("gadgets endpoint goodwill ceiling", [], 10)
    assert [h.item_id for h in hits] == ["pub.md#p000"]
    assert service.reasons_not_ready() == ()


@pytest.mark.django_db
def test_ready_endpoint_lists_missing_data_now_that_the_pipeline_is_configured() -> None:
    set_container(build_container(settings.SAGE_CONFIG_PATH))
    reasons = Client().get("/api/v1/ready").json()["error"]["details"]["reasons"]
    assert any("run ingestion" in r for r in reasons)
    assert "answering pipeline not configured" not in reasons


@pytest.mark.django_db
def test_indexed_text_carries_title_and_headings_but_citations_do_not() -> None:
    doc = _doc("pub.md")
    doc.title = "Payout schedule"
    doc.save()
    passage = _passage(doc, "Pro: 2 business days.")
    passage.heading_path = ["Payout schedule", "Standard"]
    passage.save()
    (indexed,) = DjangoContextualPassageSource().iter_public_passages()
    assert indexed.indexable_text == "Payout schedule > Standard. Pro: 2 business days."
    assert models.Passage.objects.get(pk=passage.pk).indexable_text == "Pro: 2 business days."


@pytest.mark.django_db
def test_contextual_source_skips_internal_and_emptied_passages() -> None:
    public, internal = _doc("pub.md"), _doc("int.txt", audience="internal")
    _passage(public, "")  # fully quarantined passages are empty and must not be indexed
    _passage(internal, "Internal wording.")
    assert list(DjangoContextualPassageSource().iter_public_passages()) == []
