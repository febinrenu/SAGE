"""Django ORM adapters for the repository ports."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Iterable, Sequence
from datetime import datetime

import numpy as np
from django.db import transaction
from numpy.typing import NDArray

from sage.application.answering.conversation import ConversationState, TurnRecord
from sage.application.answering.knowledge import KnowledgeData, KnowledgePassage, tokens_of
from sage.application.ingestion.report import IngestionReport
from sage.application.ports import AskRequest, PublicPassage
from sage.application.understanding.graph_types import DocInfo, EvidenceGraph, GraphInputs
from sage.application.understanding.layer import ClaimLayer, ExtractionInput
from sage.domain.answers import AskResult
from sage.domain.changes import ChangeEvent, ChangeKind
from sage.domain.claims import Claim, EnumerationClaim, ExtractionMethod, Polarity
from sage.domain.documents import (
    DocType,
    DocumentUnderstanding,
    HiddenLocation,
    HiddenSpan,
    ParsedDocument,
    PassageKind,
)
from sage.domain.documents import Passage as Passage_
from sage.domain.normalize import value_from_dict, value_to_dict
from sage.infrastructure.persistence import models as m
from sage.infrastructure.persistence.models import (
    Document,
    IngestionRun,
    Passage,
    PassageEmbedding,
    QuarantinedSpan,
)


def parsed_from_row(row: Document) -> ParsedDocument:
    """Rebuild the parsed form of a stored document (passages in order)."""
    passages = tuple(
        Passage_(
            passage_id=p.passage_id,
            doc_id=row.doc_id,
            ordinal=p.ordinal,
            kind=PassageKind(p.kind),
            heading_path=tuple(p.heading_path),
            text=p.text,
            indexable_text=p.indexable_text,
            char_start=p.char_start,
            char_end=p.char_end,
            content_hash=p.content_hash,
            author=p.author,
            posted_at=p.posted_at,
            entry_date=p.entry_date,
        )
        for p in sorted(row.passages.all(), key=lambda x: x.ordinal)
    )
    return ParsedDocument(
        doc_id=row.doc_id,
        title=row.title,
        format=row.format,
        canonical_text=row.canonical_text,
        passages=passages,
        content_hash=row.content_hash,
        raw_text=row.raw_text,
        hidden_spans=tuple(
            HiddenSpan(HiddenLocation(s["location"]), s["text"]) for s in row.hidden_spans
        ),
        metadata=dict(row.metadata),
        warnings=tuple(row.parse_warnings),
    )


class DjangoDocumentRepository:
    def content_hash(self, doc_id: str) -> str | None:
        return Document.objects.filter(doc_id=doc_id).values_list("content_hash", flat=True).first()

    def save_parsed(self, document: ParsedDocument) -> None:
        with transaction.atomic():
            row, _ = Document.objects.update_or_create(
                doc_id=document.doc_id,
                defaults={
                    "title": document.title,
                    "format": document.format,
                    "content_hash": document.content_hash,
                    "raw_text": document.raw_text or document.canonical_text,
                    "canonical_text": document.canonical_text,
                    "is_empty": document.is_empty,
                    "metadata": dict(document.metadata),
                    "hidden_spans": [
                        {"location": span.location.value, "text": span.text}
                        for span in document.hidden_spans
                    ],
                    "parse_warnings": list(document.warnings),
                },
            )
            # Replacing passages cascades to anything derived from the old text (claims, spans).
            row.passages.all().delete()
            Passage.objects.bulk_create(
                [
                    Passage(
                        passage_id=p.passage_id,
                        document=row,
                        ordinal=p.ordinal,
                        kind=p.kind.value,
                        heading_path=list(p.heading_path),
                        text=p.text,
                        indexable_text=p.indexable_text,
                        char_start=p.char_start,
                        char_end=p.char_end,
                        author=p.author,
                        posted_at=p.posted_at,
                        entry_date=p.entry_date,
                        content_hash=p.content_hash,
                        token_count=len(p.text.split()),
                    )
                    for p in document.passages
                ]
            )

    def doc_ids(self) -> list[str]:
        return list(Document.objects.order_by("doc_id").values_list("doc_id", flat=True))

    def delete_documents(self, doc_ids: Sequence[str]) -> None:
        Document.objects.filter(doc_id__in=list(doc_ids)).delete()

    def record_run(
        self, report: IngestionReport, started_at: datetime, finished_at: datetime
    ) -> None:
        IngestionRun.objects.create(
            started_at=started_at,
            finished_at=finished_at,
            corpus_hash=report.corpus_hash,
            counts=report.counts,
            warnings=[{"doc_id": doc, "message": msg} for doc, msg in report.warnings]
            + [{"doc_id": doc, "message": f"FAILED: {msg}"} for doc, msg in report.failed],
        )


class DjangoUnderstandingRepository:
    """Reads parsed documents back from the store and writes the understanding layer."""

    def load_documents(self) -> list[ParsedDocument]:
        rows = Document.objects.prefetch_related("passages").order_by("doc_id")
        return [parsed_from_row(row) for row in rows]

    def save_understanding(self, results: Sequence[DocumentUnderstanding]) -> None:
        with transaction.atomic():
            for result in results:
                date = result.date
                Document.objects.filter(doc_id=result.doc_id).update(
                    doc_type=result.doc_type.value,
                    doc_type_conf=result.doc_type_confidence,
                    doc_type_features=dict(result.doc_type_features),
                    doc_type_rationale=result.doc_type_rationale,
                    stated_date=date.stated_date,
                    date_source=date.source.value,
                    date_conf=date.confidence,
                    is_dated=date.is_dated,
                    inferred_date_upper_bound=date.inferred_upper_bound,
                    audience=result.audience.value,
                    sensitivity_evidence={
                        "markers": list(result.sensitivity_evidence),
                        "effective_dates": [d.isoformat() for d in date.effective_dates],
                    },
                    topic_label=result.topic_label,
                    duplicate_cluster_id=result.duplicate_cluster_id,
                )
                QuarantinedSpan.objects.filter(document_id=result.doc_id).delete()
                QuarantinedSpan.objects.bulk_create(
                    [
                        QuarantinedSpan(
                            document_id=result.doc_id,
                            passage_id=f.passage_id,
                            span_text=f.span_text,
                            location=f.location,
                            detector=f.detector,
                            score=f.score,
                            reason=f.reason,
                        )
                        for f in result.findings
                    ]
                )
                for passage in Passage.objects.filter(document_id=result.doc_id):
                    text = result.indexable_text.get(passage.passage_id, passage.text)
                    if passage.indexable_text != text:
                        passage.indexable_text = text
                        passage.save(update_fields=["indexable_text"])

    def embedded_passages(self) -> dict[str, tuple[str, str]]:
        return {
            pid: (model, digest)
            for pid, model, digest in PassageEmbedding.objects.values_list(
                "passage_id", "model_id", "content_hash"
            )
        }

    def save_embeddings(self, items: Sequence[tuple[str, str, str, NDArray[np.float32]]]) -> None:
        with transaction.atomic():
            for passage_id, model_id, digest, vector in items:
                PassageEmbedding.objects.update_or_create(
                    passage_id=passage_id,
                    defaults={
                        "model_id": model_id,
                        "dim": int(vector.shape[0]),
                        "vector": vector.astype(np.float32).tobytes(),
                        "content_hash": digest,
                    },
                )


class DjangoPassageSource:
    """Public, non-empty indexable passages only: internal documents never reach an index."""

    def iter_public_passages(self) -> Iterable[PublicPassage]:
        rows = (
            Passage.objects.filter(document__audience="public")
            .exclude(indexable_text="")
            .order_by("passage_id")
            .values_list("passage_id", "document_id", "indexable_text")
        )
        for passage_id, doc_id, text in rows:
            yield PublicPassage(passage_id=passage_id, doc_id=doc_id, indexable_text=text)


class DjangoClaimLayerRepository:
    """Loads cleaned public documents and stores the claim layer, replacing it wholesale."""

    def load_extraction_inputs(self) -> list[ExtractionInput]:
        rows = Document.objects.filter(audience="public").prefetch_related("passages")
        inputs: list[ExtractionInput] = []
        for row in rows.order_by("doc_id"):
            parsed = parsed_from_row(row)
            texts = {p.passage_id: p.indexable_text for p in parsed.passages}
            inputs.append(
                ExtractionInput(
                    document=parsed,
                    texts=texts,
                    doc_type=DocType(row.doc_type),
                    doc_date=row.stated_date,
                )
            )
        return inputs

    def save_claim_layer(self, layer: ClaimLayer) -> None:
        with transaction.atomic():
            for model in (
                m.Relation,
                m.FactState,
                m.ReliabilityStat,
                m.Claim,
                m.EnumerationClaim,
                m.EntityAlias,
                m.ChangeEvent,
                m.UnparsedEntry,
                m.Entity,
            ):
                model.objects.all().delete()

            entities = {
                (kind, name): m.Entity(kind=kind, canonical_name=name)
                for kind, name in layer.entities
            }
            m.Entity.objects.bulk_create(entities.values())
            subjects = {name: ent for (kind, name), ent in entities.items() if kind == "subject"}

            event_rows = [
                m.ChangeEvent(
                    passage_id=e.passage_id,
                    effective_date=e.effective_date,
                    kind=e.kind.value,
                    subject_entity=subjects.get(e.subject),
                    subject_text=e.subject,
                    attribute_key=e.attribute,
                    canonical_key=e.canonical_key,
                    group_id=e.group_id,
                    scope=[list(q) for q in e.scope],
                    old_value_norm=value_to_dict(e.old_value) if e.old_value else None,
                    new_value_norm=value_to_dict(e.new_value) if e.new_value else None,
                    old_value_text=e.old_value_text,
                    new_value_text=e.new_value_text,
                    sunset_date=e.sunset_date,
                )
                for e in layer.events
            ]
            m.ChangeEvent.objects.bulk_create(event_rows)
            event_by_id = {e.event_id: row for e, row in zip(layer.events, event_rows, strict=True)}

            m.Claim.objects.bulk_create(
                [
                    m.Claim(
                        passage_id=c.passage_id,
                        subject_entity=subjects.get(c.subject),
                        subject_text=c.subject,
                        attribute_key=c.attribute,
                        qualifiers=[list(q) for q in c.qualifiers],
                        canonical_key=c.canonical_key,
                        group_id=c.group_id,
                        value_text=c.value_text,
                        value_norm=value_to_dict(c.value),
                        value_kind=c.value.kind.value,
                        polarity=c.polarity.value,
                        asserted_at=c.asserted_at,
                        extraction_method=c.extraction_method.value,
                        extraction_conf=c.extraction_confidence,
                        verified=True,
                    )
                    for c in layer.claims
                ]
            )
            m.EnumerationClaim.objects.bulk_create(
                [
                    m.EnumerationClaim(
                        passage_id=e.passage_id,
                        entity_kind=e.entity_kind,
                        members=list(e.members),
                        closed=e.closed,
                    )
                    for e in layer.enumerations
                ]
            )
            m.UnparsedEntry.objects.bulk_create(
                [
                    m.UnparsedEntry(
                        passage_id=u.passage_id, entry_date=u.entry_date, reason=u.reason
                    )
                    for u in layer.unparsed
                ]
            )
            alias_entities = {name: ent for (_, name), ent in entities.items()}
            m.EntityAlias.objects.bulk_create(
                [
                    m.EntityAlias(
                        alias=a.alias,
                        entity=alias_entities[a.entity],
                        valid_from=a.valid_from,
                        source_event=event_by_id.get(a.source_event_id),
                    )
                    for a in layer.aliases
                ]
            )


def _pairs(raw: object) -> tuple[tuple[str, str], ...]:
    return tuple((str(k), str(v)) for k, v in raw) if isinstance(raw, list) else ()


class DjangoEvidenceGraphRepository:
    """Reads the claim layer of public documents and writes the evidence graph."""

    def load_graph_inputs(self) -> GraphInputs:
        docs = {
            d.doc_id: DocInfo(
                d.doc_id, d.title, DocType(d.doc_type), d.stated_date, d.duplicate_cluster_id
            )
            for d in Document.objects.filter(audience="public")
        }
        claims = tuple(
            Claim(
                claim_id=str(c.pk),
                passage_id=c.passage_id,
                doc_id=c.passage.document_id,
                subject=c.subject_text,
                attribute=c.attribute_key,
                qualifiers=_pairs(c.qualifiers),
                value_text=c.value_text,
                value=value_from_dict(c.value_norm),
                polarity=Polarity(c.polarity),
                asserted_at=c.asserted_at,
                extraction_method=ExtractionMethod(c.extraction_method),
                extraction_confidence=c.extraction_conf,
                canonical_key=c.canonical_key,
                group_id=c.group_id,
            )
            for c in m.Claim.objects.select_related("passage").order_by("pk")
            if c.passage.document_id in docs
        )
        events = tuple(
            ChangeEvent(
                event_id=str(e.pk),
                passage_id=e.passage_id,
                doc_id=e.passage.document_id,
                effective_date=e.effective_date,
                kind=ChangeKind(e.kind),
                subject=e.subject_text,
                attribute=e.attribute_key,
                scope=_pairs(e.scope),
                old_value=value_from_dict(e.old_value_norm) if e.old_value_norm else None,
                new_value=value_from_dict(e.new_value_norm) if e.new_value_norm else None,
                old_value_text=e.old_value_text,
                new_value_text=e.new_value_text,
                sunset_date=e.sunset_date,
                canonical_key=e.canonical_key,
                group_id=e.group_id,
            )
            for e in m.ChangeEvent.objects.select_related("passage").order_by("pk")
        )
        return GraphInputs(claims=claims, events=events, docs=docs)

    def save_graph(self, graph: EvidenceGraph) -> None:
        from django.utils import timezone

        with transaction.atomic():
            for model in (m.Relation, m.FactState, m.ReliabilityStat):
                model.objects.all().delete()
            m.Relation.objects.bulk_create(
                [
                    m.Relation(
                        relation_type=r.relation_type.value,
                        src_claim_id=int(r.src_claim_id),
                        dst_claim_id=int(r.dst_claim_id) if r.dst_claim_id else None,
                        dst_event_id=int(r.dst_event_id) if r.dst_event_id else None,
                        basis={"text": r.basis},
                        method=r.method,
                    )
                    for r in graph.relations
                ]
            )
            now = timezone.now()
            m.FactState.objects.bulk_create(
                [
                    m.FactState(
                        canonical_key=s.canonical_key,
                        subject_text=s.subject,
                        attribute_key=s.attribute,
                        qualifiers=[list(q) for q in s.qualifiers],
                        current_value_norm=value_to_dict(s.current_value)
                        if s.current_value
                        else None,
                        status=s.status.value,
                        winning_claims=list(s.winning_claim_ids),
                        superseded_claims=list(s.superseded_claim_ids),
                        conflicting_claims=list(s.conflicting_claim_ids),
                        basis_text=s.basis_text,
                        confidence=s.confidence,
                        computed_at=now,
                    )
                    for s in graph.fact_states
                ]
            )
            m.ReliabilityStat.objects.bulk_create(
                [
                    m.ReliabilityStat(
                        scope=r.scope.value,
                        scope_id=r.scope_id,
                        alpha=r.alpha,
                        beta=r.beta,
                        adjudicated_n=r.adjudicated_n,
                        staleness=r.staleness,
                    )
                    for r in graph.reliability
                ]
            )
            for doc_id, update in graph.doc_updates.items():
                Document.objects.filter(doc_id=doc_id).update(
                    reliability_alpha=update.alpha,
                    reliability_beta=update.beta,
                    staleness=update.staleness,
                    inferred_date_upper_bound=update.inferred_upper_bound,
                )


class DjangoKnowledgeRepository:
    """Public passages and enumerations for the answering read model."""

    def load_knowledge_data(self) -> KnowledgeData:
        passages = tuple(
            KnowledgePassage(
                passage_id=p.passage_id,
                doc_id=p.document_id,
                title=p.document.title,
                doc_type=DocType(p.document.doc_type),
                # A changelog entry or a forum post carries its own date, which is the one that
                # matters, not the date of the document that contains it.
                doc_date=p.entry_date or p.posted_at or p.document.stated_date,
                text=p.text,
                indexable_text=p.indexable_text,
                heading_path=tuple(p.heading_path),
                reliability=p.document.reliability_alpha
                / (p.document.reliability_alpha + p.document.reliability_beta),
                staleness=p.document.staleness,
            )
            for p in Passage.objects.filter(document__audience="public")
            .exclude(indexable_text="")
            .select_related("document")
            .order_by("passage_id")
        )
        enumerations = tuple(
            EnumerationClaim(e.passage_id, e.entity_kind, tuple(e.members), e.closed)
            for e in m.EnumerationClaim.objects.filter(passage__document__audience="public")
        )
        internal: set[str] = set()
        for text in Passage.objects.filter(document__audience="internal").values_list(
            "text", flat=True
        ):
            internal.update(tokens_of(text))
        return KnowledgeData(passages, enumerations, frozenset(internal))


class DjangoConversationStore:
    """Conversation state and a redacted record of every turn, keyed by conversation id."""

    @staticmethod
    def _uuid(conversation_id: str) -> uuid.UUID | None:
        try:
            return uuid.UUID(conversation_id)
        except ValueError:
            return None

    def get(self, conversation_id: str) -> ConversationState | None:
        key = self._uuid(conversation_id)
        row = m.Conversation.objects.filter(pk=key).first() if key else None
        if row is None:
            return None
        pending = row.pending_clarification or {}
        return ConversationState(
            effective_question=row.last_question,
            bound=dict(row.bound_qualifiers),
            pending_dimension=pending.get("dimension"),
            pending_options=tuple(pending.get("options", ())),
        )

    def save(self, conversation_id: str, state: ConversationState, turn: TurnRecord) -> None:
        key = self._uuid(conversation_id)
        if key is None:
            return
        pending = (
            {"dimension": state.pending_dimension, "options": list(state.pending_options)}
            if state.pending_dimension
            else None
        )
        with transaction.atomic():
            row, _ = m.Conversation.objects.update_or_create(
                pk=key,
                defaults={
                    "last_question": state.effective_question,
                    "bound_qualifiers": dict(state.bound),
                    "pending_clarification": pending,
                },
            )
            m.Turn.objects.create(
                conversation=row,
                ordinal=row.turns.count() + 1,
                question_redacted=turn.asked or turn.question,
                response=dict(turn.payload)
                or {"reason_code": turn.reason_code, "answer": turn.answer},
                status=turn.status,
            )


class DjangoAskTraceSink:
    """Implements `AskTraceSink`: one row per answered request, pruned after a retention window.

    The question is stored redacted and hashed; the activity and model-status views read only
    aggregates and never return question text.
    """

    def record(self, request: AskRequest, result: AskResult) -> None:
        from datetime import timedelta

        from django.conf import settings
        from django.utils import timezone

        from sage.application.answering.frame import redact_card_numbers, sanitise

        question, _ = redact_card_numbers(sanitise(request.question))
        timings = result.timings_ms
        provider, _, model = result.model.partition("/")
        m.AskTrace.objects.update_or_create(
            request_id=request.request_id[:64],
            defaults={
                "question_hash": hashlib.sha256(question.encode("utf-8")).hexdigest(),
                "redacted_question": question,
                "stage_timings": {
                    "guard": timings.guard,
                    "analysis": timings.analysis,
                    "retrieval": timings.retrieval,
                    "decision": timings.decision,
                    "generation": timings.generation,
                    "validation": timings.validation,
                    "total": result.latency_ms,
                },
                "decision": {
                    "status": result.status.value,
                    "reason_code": result.reason_code.value,
                    "citations": len(result.citations),
                    "conflicts": len(result.conflicts),
                    "confidence": result.confidence.label.value if result.confidence else None,
                    "profile": request.profile,
                },
                "provider": provider if model else "",
                "model": result.model,
            },
        )
        days = int(getattr(settings, "SAGE_TRACE_RETENTION_DAYS", 30))
        m.AskTrace.objects.filter(created_at__lt=timezone.now() - timedelta(days=days)).delete()
