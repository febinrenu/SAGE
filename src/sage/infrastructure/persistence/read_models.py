"""ORM-backed implementation of the read-only inspection queries.

Public-only is enforced here, at the source: every query filters on
``audience="public"`` so an internal document is indistinguishable from a missing one.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Q

from sage.application.read_models import JsonObject
from sage.infrastructure.persistence.models import (
    Claim,
    Conversation,
    Document,
    FactState,
    QuarantinedSpan,
)

PUBLIC = "public"
STALE_THRESHOLD = 0.5


class OrmReadModels:
    def list_documents(
        self,
        *,
        doc_type: str | None = None,
        dated: bool | None = None,
        stale: bool | None = None,
        q: str | None = None,
    ) -> list[JsonObject]:
        queryset = Document.objects.filter(audience=PUBLIC)
        if doc_type:
            queryset = queryset.filter(doc_type=doc_type)
        if dated is not None:
            queryset = queryset.filter(is_dated=dated)
        if stale is not None:
            condition = Q(staleness__gte=STALE_THRESHOLD)
            queryset = queryset.filter(condition if stale else ~condition)
        if q:
            queryset = queryset.filter(Q(title__icontains=q) | Q(doc_id__icontains=q))
        return [_document_summary(doc) for doc in queryset.order_by("doc_id")]

    def get_document(self, doc_id: str) -> JsonObject | None:
        doc = Document.objects.filter(doc_id=doc_id, audience=PUBLIC).first()
        if doc is None:
            return None
        passages = [
            {
                "passage_id": p.passage_id,
                "ordinal": p.ordinal,
                "kind": p.kind,
                "heading_path": p.heading_path,
                # Quarantined text has already been removed from indexable_text.
                "text": p.indexable_text,
                "author": p.author,
                "date": _iso(p.posted_at or p.entry_date),
            }
            for p in doc.passages.order_by("ordinal")
        ]
        quarantined = [
            {
                "passage_id": span.passage_id,
                "location": span.location,
                "detector": span.detector,
                "score": span.score,
                "reason": span.reason,
                "text": "[redacted]",
            }
            for span in QuarantinedSpan.objects.filter(document=doc).order_by("id")
        ]
        return {**_document_summary(doc), "passages": passages, "quarantined_spans": quarantined}

    def list_facts(self, *, key: str | None = None, status: str | None = None) -> list[JsonObject]:
        queryset = FactState.objects.all()
        if key:
            queryset = queryset.filter(canonical_key=key)
        if status:
            queryset = queryset.filter(status=status)
        return [_fact_summary(f) for f in queryset.order_by("canonical_key")]

    def get_fact(self, canonical_key: str) -> JsonObject | None:
        fact = FactState.objects.filter(canonical_key=canonical_key).first()
        if fact is None:
            return None
        return {
            **_fact_summary(fact),
            "winning_claims": _claims(fact.winning_claims),
            "superseded_claims": _claims(fact.superseded_claims),
            "conflicting_claims": _claims(fact.conflicting_claims),
        }

    def list_conflicts(self, *, status: str | None = None) -> list[JsonObject]:
        queryset = FactState.objects.exclude(conflicting_claims=[]).exclude(
            conflicting_claims__isnull=True
        )
        if status == "unresolved":
            queryset = queryset.filter(status="unresolved")
        elif status == "resolved":
            queryset = queryset.exclude(status="unresolved")
        return [_fact_summary(f) for f in queryset.order_by("canonical_key")]

    def get_conversation(self, conversation_id: str) -> JsonObject | None:
        try:
            key = uuid.UUID(conversation_id)
        except ValueError:
            return None
        conversation = Conversation.objects.filter(id=key).first()
        if conversation is None:
            return None
        turns = [
            {
                "ordinal": t.ordinal,
                "question": t.question_redacted,
                "status": t.status,
                "response": t.response,
                "created_at": t.created_at.isoformat(),
            }
            for t in conversation.turns.order_by("ordinal")
        ]
        pending = conversation.pending_clarification or None
        return {
            "conversation_id": str(conversation.id),
            "created_at": conversation.created_at.isoformat(),
            # Conditions the customer has established so far (they carry into follow-ups).
            "bound_qualifiers": dict(conversation.bound_qualifiers or {}),
            "pending_clarification": pending,
            "turns": turns,
        }


def _iso(value: Any) -> str | None:
    return value.isoformat() if value else None


def _document_summary(doc: Document) -> JsonObject:
    return {
        "doc_id": doc.doc_id,
        "title": doc.title,
        "format": doc.format,
        "doc_type": doc.doc_type,
        "doc_type_confidence": doc.doc_type_conf,
        "stated_date": _iso(doc.stated_date),
        "date_source": doc.date_source,
        "is_dated": doc.is_dated,
        "inferred_date_upper_bound": _iso(doc.inferred_date_upper_bound),
        "topic": doc.topic_label,
        "duplicate_cluster_id": doc.duplicate_cluster_id,
        "reliability": {"alpha": doc.reliability_alpha, "beta": doc.reliability_beta},
        "staleness": doc.staleness,
    }


def _fact_summary(fact: FactState) -> JsonObject:
    return {
        "fact_key": fact.canonical_key,
        "subject": fact.subject_text,
        "attribute": fact.attribute_key,
        "qualifiers": fact.qualifiers,
        "current_value": fact.current_value_norm,
        "status": fact.status,
        "basis": fact.basis_text,
        "confidence": fact.confidence,
    }


def _claims(ids: Any) -> list[JsonObject]:
    """Claims by id, restricted to public documents."""
    wanted = [i for i in (ids or []) if isinstance(i, int)]
    claims = Claim.objects.filter(id__in=wanted, passage__document__audience=PUBLIC).select_related(
        "passage"
    )
    return [
        {
            "claim_id": c.id,
            "passage_id": c.passage_id,
            "doc_id": c.passage.document_id,
            "value_text": c.value_text,
            "asserted_at": _iso(c.asserted_at),
        }
        for c in claims.order_by("id")
    ]
