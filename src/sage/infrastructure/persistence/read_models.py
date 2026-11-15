"""ORM-backed implementation of the read-only inspection queries.

Public-only is enforced here, at the source: every query filters on
``audience="public"`` so an internal document is indistinguishable from a missing one.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from datetime import timedelta
from typing import Any

from django.db.models import Q
from django.utils import timezone

from sage.application.read_models import JsonObject
from sage.infrastructure.persistence.models import (
    AskTrace,
    Claim,
    Conversation,
    Document,
    FactState,
    IngestionRun,
    Passage,
    QuarantinedSpan,
    UnparsedEntry,
)

PUBLIC = "public"
STALE_THRESHOLD = 0.5
UNCERTAIN_TYPE = 0.6  # a type assigned with less confidence than this is listed for review
EXTRACTIVE_MODEL = "extractive-fallback"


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
        return {
            **_document_summary(doc),
            "doc_type_rationale": doc.doc_type_rationale,
            "date_confidence": doc.date_conf,
            "passages": passages,
            "quarantined_spans": quarantined,
        }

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

    # ---------------------------------------------------------------- aggregates

    def corpus_overview(self) -> JsonObject:
        """Counts over public documents, plus what was kept out (as numbers only)."""
        public = Document.objects.filter(audience=PUBLIC)
        by_type = Counter(public.values_list("doc_type", flat=True))
        topics = Counter(t for t in public.values_list("topic_label", flat=True) if t)
        run = IngestionRun.objects.order_by("-started_at").first()
        return {
            "documents": public.count(),
            "documents_by_type": dict(sorted(by_type.items())),
            "dated": public.filter(is_dated=True).count(),
            "undated": public.filter(is_dated=False).count(),
            "passages": Passage.objects.filter(document__audience=PUBLIC).count(),
            "quarantined_spans": QuarantinedSpan.objects.filter(document__audience=PUBLIC).count(),
            "restricted_documents_excluded": Document.objects.exclude(audience=PUBLIC).count(),
            "topics": [
                {"label": label, "documents": count}
                for label, count in sorted(topics.items(), key=lambda kv: (-kv[1], kv[0]))
            ],
            "last_ingestion": None
            if run is None
            else {
                "started_at": _iso(run.started_at),
                "finished_at": _iso(run.finished_at),
                "counts": run.counts,
                "warnings": len(run.warnings or []),
            },
        }

    def source_quality(self) -> JsonObject:
        """The source-quality layer's judgement calls, public documents only."""
        public = Document.objects.filter(audience=PUBLIC).order_by("doc_id")
        clusters: dict[str, list[JsonObject]] = {}
        for doc in public.exclude(duplicate_cluster_id__isnull=True):
            clusters.setdefault(str(doc.duplicate_cluster_id), []).append(
                {"doc_id": doc.doc_id, "title": doc.title, "stated_date": _iso(doc.stated_date)}
            )
        date_sources = Counter(public.values_list("date_source", flat=True))
        spans = QuarantinedSpan.objects.filter(document__audience=PUBLIC).select_related("document")
        return {
            "undated": [
                {
                    "doc_id": d.doc_id,
                    "title": d.title,
                    "doc_type": d.doc_type,
                    "inferred_date_upper_bound": _iso(d.inferred_date_upper_bound),
                }
                for d in public.filter(is_dated=False)
            ],
            "date_sources": dict(sorted(date_sources.items())),
            "duplicate_clusters": [
                {"cluster_id": cid, "documents": docs}
                for cid, docs in sorted(clusters.items())
                if len(docs) > 1
            ],
            "uncertain_types": [
                {
                    "doc_id": d.doc_id,
                    "title": d.title,
                    "doc_type": d.doc_type,
                    "confidence": d.doc_type_conf,
                    "rationale": d.doc_type_rationale,
                }
                for d in public.filter(doc_type_conf__lt=UNCERTAIN_TYPE)
            ],
            "quarantine": [
                {
                    "doc_id": s.document_id,
                    "title": s.document.title,
                    "passage_id": s.passage_id,
                    "location": s.location,
                    "detector": s.detector,
                    "reason": s.reason,
                    "score": s.score,
                }
                for s in spans.order_by("document_id", "id")
            ],
            "restricted_documents_excluded": Document.objects.exclude(audience=PUBLIC).count(),
        }

    def unparsed_entries(self) -> list[JsonObject]:
        entries = UnparsedEntry.objects.filter(passage__document__audience=PUBLIC).select_related(
            "passage"
        )
        return [
            {
                "passage_id": e.passage_id,
                "doc_id": e.passage.document_id,
                "entry_date": _iso(e.entry_date),
                "reason": e.reason,
                "text": e.passage.indexable_text,
            }
            for e in entries.order_by("entry_date", "passage_id")
        ]

    def activity(self, days: int) -> JsonObject:
        """Aggregates over request traces. No question text and no request ids, ever."""
        since = timezone.now() - timedelta(days=days)
        traces = list(
            AskTrace.objects.filter(created_at__gte=since).values(
                "created_at", "decision", "stage_timings", "model"
            )
        )
        per_day: dict[str, Counter[str]] = defaultdict(Counter)
        latencies: list[int] = []
        models: Counter[str] = Counter()
        fallbacks = 0
        for t in traces:
            outcome = str((t["decision"] or {}).get("status", "unknown"))
            per_day[t["created_at"].date().isoformat()][outcome] += 1
            total = (t["stage_timings"] or {}).get("total")
            if isinstance(total, int):
                latencies.append(total)
            model = t["model"] or "unknown"
            models[model] += 1
            fallbacks += int(model == EXTRACTIVE_MODEL)
        return {
            "days": days,
            "questions": len(traces),
            "per_day": [
                {"date": day, "by_status": dict(sorted(counts.items()))}
                for day, counts in sorted(per_day.items())
            ],
            "latency_ms": {"p50": _percentile(latencies, 50), "p95": _percentile(latencies, 95)},
            "models": dict(models.most_common()),
            "fallback_rate": fallbacks / len(traces) if traces else None,
        }

    def model_outcomes(self, limit: int = 500) -> JsonObject:
        """Recent outcomes per model from the last `limit` traces (no live provider calls)."""
        traces = list(
            AskTrace.objects.order_by("-created_at").values("model", "decision", "stage_timings")[
                :limit
            ]
        )
        requests: Counter[str] = Counter()
        statuses: dict[str, Counter[str]] = defaultdict(Counter)
        latencies: dict[str, list[int]] = defaultdict(list)
        for t in traces:
            name = t["model"] or "unknown"
            requests[name] += 1
            statuses[name][str((t["decision"] or {}).get("status", "unknown"))] += 1
            total = (t["stage_timings"] or {}).get("total")
            if isinstance(total, int):
                latencies[name].append(total)
        return {
            "window": len(traces),
            "models": [
                {
                    "model": name,
                    "requests": count,
                    "by_status": dict(sorted(statuses[name].items())),
                    "latency_p50_ms": _percentile(latencies[name], 50),
                }
                for name, count in requests.most_common()
            ],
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
    """Claims by id, restricted to public documents.

    Fact states store claim ids as strings (the domain's identifier type); integers from older
    rows are accepted too. Anything else is ignored.
    """
    wanted = [
        int(i) for i in (ids or []) if isinstance(i, int) or (isinstance(i, str) and i.isdigit())
    ]
    claims = Claim.objects.filter(id__in=wanted, passage__document__audience=PUBLIC).select_related(
        "passage"
    )
    return [
        {
            "claim_id": str(c.id),
            "passage_id": c.passage_id,
            "doc_id": c.passage.document_id,
            "value_text": c.value_text,
            "asserted_at": _iso(c.asserted_at),
        }
        for c in claims.order_by("id")
    ]


def _percentile(values: list[int], pct: int) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * (len(ordered) - 1))))
    return ordered[index]
