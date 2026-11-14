"""Deterministic export of the verified understanding layer.

The snapshot lets anyone inspect, diff and reload what was learned without calling a model: keys
are sorted, there are no timestamps and no database ids, so unchanged input gives an identical file.
"""

from __future__ import annotations

import json
from typing import Any

from sage.infrastructure.persistence import models as m

SNAPSHOT_VERSION = 1


def _quals(raw: Any) -> list[list[str]]:
    return [[str(k), str(v)] for k, v in raw] if isinstance(raw, list) else []


def build_snapshot() -> dict[str, Any]:
    documents = [
        {
            "doc_id": d.doc_id,
            "title": d.title,
            "format": d.format,
            "content_hash": d.content_hash,
            "doc_type": d.doc_type,
            "doc_type_confidence": d.doc_type_conf,
            "doc_type_rationale": d.doc_type_rationale,
            "stated_date": d.stated_date.isoformat() if d.stated_date else None,
            "date_source": d.date_source,
            "inferred_date_upper_bound": (
                d.inferred_date_upper_bound.isoformat() if d.inferred_date_upper_bound else None
            ),
            "audience": d.audience,
            "topic": d.topic_label,
            "duplicate_cluster": d.duplicate_cluster_id,
            "reliability": {"alpha": d.reliability_alpha, "beta": d.reliability_beta},
            "staleness": d.staleness,
        }
        for d in m.Document.objects.order_by("doc_id")
    ]
    claims = [
        {
            "passage_id": c.passage_id,
            "subject": c.subject_text,
            "attribute": c.attribute_key,
            "qualifiers": _quals(c.qualifiers),
            "value_text": c.value_text,
            "value": c.value_norm,
            "polarity": c.polarity,
            "asserted_at": c.asserted_at.isoformat() if c.asserted_at else None,
            "canonical_key": c.canonical_key,
            "group_id": c.group_id,
            "extraction_method": c.extraction_method,
            "extraction_confidence": c.extraction_conf,
        }
        for c in m.Claim.objects.order_by("passage_id", "attribute_key", "value_text", "pk")
    ]
    events = [
        {
            "passage_id": e.passage_id,
            "effective_date": e.effective_date.isoformat(),
            "kind": e.kind,
            "subject": e.subject_text,
            "attribute": e.attribute_key,
            "scope": _quals(e.scope),
            "old_value_text": e.old_value_text,
            "new_value_text": e.new_value_text,
            "sunset_date": e.sunset_date.isoformat() if e.sunset_date else None,
            "old_value": e.old_value_norm,
            "new_value": e.new_value_norm,
            "canonical_key": e.canonical_key,
            "group_id": e.group_id,
        }
        for e in m.ChangeEvent.objects.order_by(
            "effective_date", "passage_id", "subject_text", "pk"
        )
    ]
    fact_states = [
        {
            "canonical_key": s.canonical_key,
            "subject": s.subject_text,
            "attribute": s.attribute_key,
            "qualifiers": _quals(s.qualifiers),
            "current_value": s.current_value_norm,
            "status": s.status,
            "basis": s.basis_text,
            "confidence": s.confidence,
        }
        for s in m.FactState.objects.order_by("canonical_key")
    ]
    return {
        "version": SNAPSHOT_VERSION,
        "documents": documents,
        "claims": claims,
        "events": events,
        "aliases": [
            {
                "alias": a.alias,
                "entity": a.entity.canonical_name,
                "valid_from": a.valid_from.isoformat(),
            }
            for a in m.EntityAlias.objects.select_related("entity").order_by("alias")
        ],
        "enumerations": [
            {
                "passage_id": e.passage_id,
                "kind": e.entity_kind,
                "members": e.members,
                "closed": e.closed,
            }
            for e in m.EnumerationClaim.objects.order_by("passage_id", "entity_kind")
        ],
        "unparsed": [
            {
                "passage_id": u.passage_id,
                "entry_date": u.entry_date.isoformat() if u.entry_date else None,
                "reason": u.reason,
            }
            for u in m.UnparsedEntry.objects.order_by("passage_id")
        ],
        "fact_states": fact_states,
        "reliability": [
            {
                "scope": r.scope,
                "id": r.scope_id,
                "alpha": r.alpha,
                "beta": r.beta,
                "adjudicated": r.adjudicated_n,
                "staleness": r.staleness,
            }
            for r in m.ReliabilityStat.objects.order_by("scope", "scope_id")
        ],
        "quarantined": [
            {
                "doc_id": q.document_id,
                "passage_id": q.passage_id,
                "location": q.location,
                "detector": q.detector,
                "score": q.score,
                "reason": q.reason,
            }
            for q in m.QuarantinedSpan.objects.order_by("document_id", "pk")
        ],
    }


def render_snapshot() -> str:
    return json.dumps(build_snapshot(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
