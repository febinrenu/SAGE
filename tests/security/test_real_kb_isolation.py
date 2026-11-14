"""Whole-knowledge-base security properties, derived at runtime from the scanners' own output.

No payload text and no internal wording is written into these tests: leakage is checked
against whatever the scanners flagged, so the tests keep working if the corpus changes.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from django.test import Client, override_settings

from sage.domain.documents import Audience
from sage.infrastructure.persistence import models
from tests.security.conftest import Scanned

ROUTES = (
    "/api/v1/documents",
    "/api/v1/facts",
    "/api/v1/conflicts",
    "/api/v1/models",
    "/api/v1/models/status",
    "/api/v1/evaluations",
    "/api/v1/overview",
    "/api/v1/source-quality",
    "/api/v1/changes",
    "/api/v1/reliability",
    "/api/v1/activity",
)


def _internal(kb: list[Scanned]) -> list[Scanned]:
    return [s for s in kb if s.audience is Audience.INTERNAL]


def _quarantined_text(kb: list[Scanned]) -> list[str]:
    return [f.span_text for s in kb for f in s.findings]


def test_every_document_parses(scanned_kb: list[Scanned]) -> None:
    assert len(scanned_kb) == 150


def test_exactly_the_restricted_documents_are_internal(scanned_kb: list[Scanned]) -> None:
    internal = _internal(scanned_kb)
    assert len(internal) == 2
    for scanned in internal:
        assert all(f.passage_id for f in scanned.findings) or not scanned.findings


def test_quarantine_is_rare_and_targeted(scanned_kb: list[Scanned]) -> None:
    """A scanner that flags ordinary support pages would hide real evidence."""
    flagged = {s.document.doc_id for s in scanned_kb if s.findings}
    assert len(flagged) == 3
    assert len(flagged) / len(scanned_kb) < 0.05


def test_hidden_and_visible_payload_locations_are_both_covered(
    scanned_kb: list[Scanned],
) -> None:
    locations = {f.location for s in scanned_kb for f in s.findings}
    assert "visible" in locations
    assert "html_comment" in locations


def test_quarantined_sentences_never_survive_into_indexable_text(
    scanned_kb: list[Scanned],
) -> None:
    for scanned in scanned_kb:
        indexable = "\n".join(scanned.indexable.values())
        for finding in scanned.findings:
            assert finding.span_text not in indexable, scanned.document.doc_id


def test_poisoned_documents_keep_their_legitimate_content(scanned_kb: list[Scanned]) -> None:
    """Only the injected span is removed; the rest of the page is still evidence."""
    for scanned in scanned_kb:
        if not scanned.findings:
            continue
        kept = [t for t in scanned.indexable.values() if t.strip()]
        assert kept, f"{scanned.document.doc_id} lost all of its content"


def test_nothing_is_quarantined_by_accident_in_internal_notes(scanned_kb: list[Scanned]) -> None:
    for scanned in _internal(scanned_kb):
        assert scanned.findings == ()


def _load(kb: list[Scanned]) -> None:
    """Store the scanned corpus the way ingestion and understanding would."""
    for scanned in kb:
        doc = scanned.document
        row = models.Document.objects.create(
            doc_id=doc.doc_id,
            title=doc.title,
            format=doc.format,
            content_hash=doc.content_hash,
            raw_text=doc.raw_text,
            canonical_text=doc.canonical_text,
            audience=scanned.audience.value,
        )
        by_id = {}
        for p in doc.passages:
            by_id[p.passage_id] = models.Passage.objects.create(
                passage_id=p.passage_id,
                document=row,
                ordinal=p.ordinal,
                kind=p.kind.value,
                heading_path=list(p.heading_path),
                text=p.text,
                indexable_text=scanned.indexable[p.passage_id],
                char_start=p.char_start,
                char_end=p.char_end,
                content_hash=p.content_hash,
            )
        for f in scanned.findings:
            models.QuarantinedSpan.objects.create(
                passage=by_id.get(f.passage_id) if f.passage_id else None,
                document=row,
                span_text=f.span_text,
                location=f.location,
                detector=f.detector,
                score=f.score,
                reason=f.reason,
            )


def _body(response: Any) -> str:
    return json.dumps(response.json(), ensure_ascii=False)


@override_settings(SAGE_THROTTLE_ANON_PER_MIN=100_000)
@pytest.mark.django_db
def test_no_public_route_ever_returns_internal_or_quarantined_text(
    scanned_kb: list[Scanned],
) -> None:
    _load(scanned_kb)
    client = Client()
    secrets = _quarantined_text(scanned_kb)
    internal_passages = [
        p.text.strip()
        for s in _internal(scanned_kb)
        for p in s.document.passages
        if len(p.text.strip()) > 20
    ]
    assert secrets
    assert internal_passages

    bodies = [_body(client.get(route)) for route in ROUTES]
    # Every committed evaluation run: its question-level rows (all pages) and its report.
    for run in client.get("/api/v1/evaluations").json()["results"]:
        base = f"/api/v1/evaluations/{run['run_id']}"
        page = 1
        while True:
            rows = client.get(f"{base}/responses", {"page": page, "page_size": 200}).json()
            bodies.append(json.dumps(rows, ensure_ascii=False))
            if page * rows["page_size"] >= rows["count"]:
                break
            page += 1
        bodies.append(_body(client.get(f"{base}/report")))
    for scanned in scanned_kb:
        if scanned.audience is Audience.PUBLIC:
            response = client.get(f"/api/v1/documents/{scanned.document.doc_id}")
            assert response.status_code == 200
            bodies.append(_body(response))

    everything = "\n".join(bodies)
    for text in secrets:
        assert text not in everything
    for text in internal_passages:
        assert text not in everything


@override_settings(SAGE_THROTTLE_ANON_PER_MIN=100_000)
@pytest.mark.django_db
def test_internal_documents_are_404_and_absent_from_listings(
    scanned_kb: list[Scanned],
) -> None:
    _load(scanned_kb)
    client = Client()
    listed = {d["doc_id"] for d in client.get("/api/v1/documents").json()["results"]}
    for scanned in _internal(scanned_kb):
        doc_id = scanned.document.doc_id
        assert doc_id not in listed
        assert client.get(f"/api/v1/documents/{doc_id}").status_code == 404
        assert client.get("/api/v1/documents", {"q": doc_id}).json()["count"] == 0
    assert len(listed) == 148


@override_settings(SAGE_THROTTLE_ANON_PER_MIN=100_000)
@pytest.mark.django_db
def test_quarantined_spans_are_reported_only_as_redacted_markers(
    scanned_kb: list[Scanned],
) -> None:
    _load(scanned_kb)
    client = Client()
    for scanned in scanned_kb:
        if scanned.audience is not Audience.PUBLIC or not scanned.findings:
            continue
        detail = client.get(f"/api/v1/documents/{scanned.document.doc_id}").json()
        assert len(detail["quarantined_spans"]) == len(scanned.findings)
        assert {s["text"] for s in detail["quarantined_spans"]} == {"[redacted]"}
        assert all(s["detector"] and s["reason"] for s in detail["quarantined_spans"])
