"""Django ORM adapters for the repository ports."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime

import numpy as np
from django.db import transaction
from numpy.typing import NDArray

from sage.application.ingestion.report import IngestionReport
from sage.application.ports import PublicPassage
from sage.application.understanding.layer import ClaimLayer, ExtractionInput
from sage.domain.documents import (
    DocType,
    DocumentUnderstanding,
    HiddenLocation,
    HiddenSpan,
    ParsedDocument,
    PassageKind,
)
from sage.domain.documents import Passage as Passage_
from sage.domain.normalize import value_to_dict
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
