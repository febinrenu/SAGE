"""The ORM schema matches its migrations and supports the core relationships."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from django.core.management import call_command
from django.db import IntegrityError

from sage.infrastructure.persistence import models


def _document() -> models.Document:
    return models.Document.objects.create(
        doc_id="a.md", title="A", format="md", content_hash="h", raw_text="t", canonical_text="t"
    )


def _passage(doc: models.Document, passage_id: str, ordinal: int) -> models.Passage:
    return models.Passage.objects.create(
        passage_id=passage_id,
        document=doc,
        ordinal=ordinal,
        kind="list_item",
        text="Limit: 1",
        indexable_text="Limit: 1",
        char_start=0,
        char_end=8,
        content_hash="h",
        entry_date=date(2026, 1, 1),
    )


@pytest.mark.django_db
def test_models_have_no_pending_migrations() -> None:
    # Raises SystemExit(1) when the models drifted from the committed migration.
    call_command("makemigrations", "--check", "--dry-run", verbosity=0)


@pytest.mark.django_db
def test_document_defaults_describe_an_undated_public_document() -> None:
    doc = _document()
    assert doc.audience == "public"
    assert doc.is_dated is False
    assert doc.stated_date is None
    assert doc.reliability_alpha == 1.0


@pytest.mark.django_db
def test_passage_order_is_unique_within_a_document() -> None:
    doc = _document()
    _passage(doc, "a.md#p000", 0)
    with pytest.raises(IntegrityError):
        _passage(doc, "a.md#p000b", 0)


@pytest.mark.django_db
def test_claim_relation_and_fact_state_round_trip() -> None:
    passage = _passage(_document(), "a.md#p000", 0)
    claim = models.Claim.objects.create(
        passage=passage,
        subject_text="api",
        attribute_key="limit",
        value_text="1",
        value_kind="number",
        extraction_method="pattern",
        verified=True,
        canonical_key="k",
    )
    event = models.ChangeEvent.objects.create(
        passage=passage, effective_date=date(2026, 1, 1), kind="changed", subject_text="api"
    )
    models.Relation.objects.create(
        relation_type="confirmed_by", src_claim=claim, dst_event=event, method="timeline"
    )
    models.FactState.objects.create(
        canonical_key="k",
        subject_text="api",
        attribute_key="limit",
        status="resolved_by_changelog",
        basis_text="because",
        computed_at=datetime(2026, 1, 2, tzinfo=UTC),
    )
    assert claim.relations_out.count() == 1
    assert models.FactState.objects.get(pk="k").status == "resolved_by_changelog"
