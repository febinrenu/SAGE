"""Public-only guarantees of the ORM read models, and the file-backed platform catalog."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from sage.infrastructure.persistence import models
from sage.infrastructure.persistence.read_models import OrmReadModels
from sage.infrastructure.platform_catalog import FilePlatformCatalog


def _doc(doc_id: str, *, audience: str = "public", **kw: object) -> models.Document:
    return models.Document.objects.create(
        doc_id=doc_id,
        title=doc_id,
        format="md",
        content_hash="h",
        raw_text="t",
        canonical_text="t",
        audience=audience,
        **kw,
    )


def _passage(doc: models.Document, text: str = "Visible.") -> models.Passage:
    return models.Passage.objects.create(
        passage_id=f"{doc.doc_id}#p000",
        document=doc,
        ordinal=0,
        kind="paragraph",
        text=text + " SECRET-INJECTION",
        indexable_text=text,
        char_start=0,
        char_end=8,
        content_hash="h",
    )


@pytest.mark.django_db
def test_internal_documents_are_invisible_everywhere() -> None:
    _doc("pub.md")
    _doc("int.txt", audience="internal")
    reader = OrmReadModels()
    assert [d["doc_id"] for d in reader.list_documents()] == ["pub.md"]
    assert reader.get_document("int.txt") is None
    assert reader.list_documents(q="int") == []


@pytest.mark.django_db
def test_document_detail_shows_indexable_text_and_redacts_quarantined_spans() -> None:
    doc = _doc("pub.md")
    passage = _passage(doc)
    models.QuarantinedSpan.objects.create(
        passage=passage,
        document=doc,
        span_text="SECRET-INJECTION",
        location="visible",
        detector="ai-directive",
        score=0.9,
        reason="addresses an AI assistant",
    )
    detail = OrmReadModels().get_document("pub.md")
    assert detail is not None
    blob = json.dumps(detail)
    assert "SECRET-INJECTION" not in blob
    assert detail["passages"][0]["text"] == "Visible."
    assert detail["quarantined_spans"][0]["text"] == "[redacted]"
    assert detail["quarantined_spans"][0]["detector"] == "ai-directive"


@pytest.mark.django_db
def test_document_filters() -> None:
    _doc("old.md", is_dated=False, staleness=0.9, doc_type="reference_article")
    _doc("new.md", is_dated=True, staleness=0.0, doc_type="changelog")
    reader = OrmReadModels()
    assert [d["doc_id"] for d in reader.list_documents(dated=True)] == ["new.md"]
    assert [d["doc_id"] for d in reader.list_documents(stale=True)] == ["old.md"]
    assert [d["doc_id"] for d in reader.list_documents(stale=False)] == ["new.md"]
    assert [d["doc_id"] for d in reader.list_documents(doc_type="changelog")] == ["new.md"]


def _claim(doc: models.Document) -> models.Claim:
    return models.Claim.objects.create(
        passage=_passage(doc),
        subject_text="limit",
        attribute_key="rate",
        canonical_key="k1",
        value_text="100",
        value_kind="number",
        extraction_method="llm",
    )


@pytest.mark.django_db
def test_facts_hide_claims_from_internal_documents() -> None:
    public, internal = _claim(_doc("pub.md")), _claim(_doc("int.txt", audience="internal"))
    models.FactState.objects.create(
        canonical_key="k1",
        subject_text="limit",
        attribute_key="rate",
        status="unresolved",
        winning_claims=[public.id],
        conflicting_claims=[public.id, internal.id],
        basis_text="two sources disagree",
        computed_at=datetime.now(UTC),
    )
    reader = OrmReadModels()
    fact = reader.get_fact("k1")
    assert fact is not None
    assert [c["doc_id"] for c in fact["conflicting_claims"]] == ["pub.md"]
    assert reader.get_fact("missing") is None
    assert [f["fact_key"] for f in reader.list_conflicts(status="unresolved")] == ["k1"]
    assert reader.list_conflicts(status="resolved") == []
    assert [f["fact_key"] for f in reader.list_facts(status="unresolved")] == ["k1"]
    assert reader.list_facts(key="nope") == []


@pytest.mark.django_db
def test_fact_claims_resolve_string_ids_as_the_graph_stores_them() -> None:
    # The evidence graph writes claim ids as strings (the domain identifier type).
    first, second = _claim(_doc("a.md")), _claim(_doc("b.md"))
    models.FactState.objects.create(
        canonical_key="k2",
        subject_text="limit",
        attribute_key="rate",
        status="unresolved",
        winning_claims=[],
        conflicting_claims=[str(first.id), str(second.id), "not-an-id"],
        basis_text="two sources disagree",
        computed_at=datetime.now(UTC),
    )
    fact = OrmReadModels().get_fact("k2")
    assert fact is not None
    assert [c["doc_id"] for c in fact["conflicting_claims"]] == ["a.md", "b.md"]


@pytest.mark.django_db
def test_conversation_lookup() -> None:
    conversation = models.Conversation.objects.create()
    models.Turn.objects.create(
        conversation=conversation, ordinal=0, question_redacted="q", status="answered", response={}
    )
    reader = OrmReadModels()
    found = reader.get_conversation(str(conversation.id))
    assert found is not None
    assert found["turns"][0]["question"] == "q"
    assert reader.get_conversation("not-a-uuid") is None
    assert reader.get_conversation("00000000-0000-4000-8000-000000000000") is None


def test_evaluation_catalog_lists_committed_runs_only(tmp_path: Path) -> None:
    run = tmp_path / "2026-11-17_hosted"
    run.mkdir()
    (run / "summary.json").write_text('{"accuracy": 0.9}', encoding="utf-8")
    (run / "config.json").write_text('{"model": "m"}', encoding="utf-8")
    scratch = tmp_path / "_scratch"
    scratch.mkdir()
    (scratch / "summary.json").write_text("{}", encoding="utf-8")
    catalog = FilePlatformCatalog(None, tmp_path)
    assert [r["run_id"] for r in catalog.list_evaluations()] == ["2026-11-17_hosted"]
    assert catalog.list_evaluations()[0]["ablation"] is None
    detail = catalog.get_evaluation("2026-11-17_hosted")
    assert detail is not None
    assert detail["config"] == {"model": "m"}
    assert catalog.get_evaluation("_scratch") is None
    assert catalog.get_evaluation("..") is None
    assert catalog.get_evaluation("missing") is None


def test_an_ablation_run_is_marked_as_one(tmp_path: Path) -> None:
    run = tmp_path / "2026-11-18_hosted_no-evidence-graph"
    run.mkdir()
    (run / "summary.json").write_text("{}", encoding="utf-8")
    (run / "config.json").write_text('{"ablation": "no-evidence-graph"}', encoding="utf-8")
    catalog = FilePlatformCatalog(None, tmp_path)
    assert catalog.list_evaluations()[0]["ablation"] == "no-evidence-graph"
    detail = catalog.get_evaluation("2026-11-18_hosted_no-evidence-graph")
    assert detail is not None
    assert detail["ablation"] == "no-evidence-graph"


def test_evaluation_catalog_with_no_results_directory(tmp_path: Path) -> None:
    assert FilePlatformCatalog(None, tmp_path / "absent").list_evaluations() == []
