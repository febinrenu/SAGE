"""Django ORM adapters for the repository ports."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from django.db import transaction

from sage.application.ingestion.report import IngestionReport
from sage.domain.documents import ParsedDocument
from sage.infrastructure.persistence.models import Document, IngestionRun, Passage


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
