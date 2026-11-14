"""Claim layer, evidence graph, snapshot and report through Django, on the synthetic corpus."""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from sage.application.ingestion.pipeline import IngestCorpus
from sage.application.understanding.build import BuildUnderstanding
from sage.application.understanding.build_graph import BuildEvidenceGraph
from sage.application.understanding.layer import CanonicalGroup, ClaimLayer
from sage.domain.changes import ChangeEvent, ChangeKind, EntityAlias, UnparsedEntry
from sage.domain.claims import Claim, EnumerationClaim, ExtractionMethod, Polarity
from sage.domain.normalize import normalize_value
from sage.infrastructure.clock import SystemClock
from sage.infrastructure.corpus import DirectoryCorpusReader
from sage.infrastructure.parsing.registry import default_parser
from sage.infrastructure.persistence import models as m
from sage.infrastructure.persistence.repositories import (
    DjangoClaimLayerRepository,
    DjangoDocumentRepository,
    DjangoEvidenceGraphRepository,
    DjangoUnderstandingRepository,
)
from sage.infrastructure.reporting.snapshot import render_snapshot
from sage.infrastructure.reporting.source_quality import render_source_quality_report
from tests.unit.understanding.test_build_understanding import HashEmbedder

SYNTHETIC = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_kb"
KEY = "key-widgets-limit"
GROUP = "grp-widgets"


def passage_id(doc_id: str, needle: str) -> str:
    return m.Passage.objects.get(document_id=doc_id, text__contains=needle).passage_id


def make_claim(doc_id: str, needle: str, text: str, when: date | None) -> Claim:
    return Claim(
        claim_id=f"{doc_id}-claim",
        passage_id=passage_id(doc_id, needle),
        doc_id=doc_id,
        subject="widgets",
        attribute="limit per team",
        qualifiers=(("plan", "Team"),),
        value_text=text,
        value=normalize_value(text),
        polarity=Polarity.AFFIRMED,
        asserted_at=when,
        extraction_method=ExtractionMethod.PATTERN_AND_LLM,
        extraction_confidence=0.9,
        canonical_key=KEY,
        group_id=GROUP,
    )


@pytest.fixture
def stored(tmp_path: Path) -> None:
    kb = tmp_path / "kb"
    shutil.copytree(SYNTHETIC, kb)
    IngestCorpus(
        DirectoryCorpusReader(kb), default_parser(), DjangoDocumentRepository(), SystemClock()
    ).run()
    BuildUnderstanding(
        DjangoUnderstandingRepository(), HashEmbedder(), None, duplicate_threshold=0.85
    ).run()

    change = ChangeEvent(
        event_id="e1",
        passage_id=passage_id("changes.md", "widget limit"),
        doc_id="changes.md",
        effective_date=date(2026, 2, 1),
        kind=ChangeKind.CHANGED,
        subject="widgets",
        attribute="limit per team",
        scope=(),
        old_value=normalize_value("25"),
        new_value=normalize_value("40"),
        old_value_text="25",
        new_value_text="40",
        canonical_key="key-event-only",
        group_id=GROUP,
    )
    rename = ChangeEvent(
        event_id="e2",
        passage_id=passage_id("changes.md", "renamed"),
        doc_id="changes.md",
        effective_date=date(2025, 6, 10),
        kind=ChangeKind.RENAMED,
        subject="Gadget view",
        attribute=None,
        scope=(),
        old_value=None,
        new_value=None,
        new_value_text="Widget view",
    )
    DjangoClaimLayerRepository().save_claim_layer(
        ClaimLayer(
            claims=(
                make_claim("guide.md", "40 widgets", "40 widgets", date(2026, 2, 10)),
                make_claim("guide-early.md", "25 widgets", "25 widgets", None),
            ),
            events=(change, rename),
            unparsed=(
                UnparsedEntry(passage_id("changes.md", "widget limit"), date(2026, 2, 1), "x"),
            ),
            enumerations=(
                EnumerationClaim(
                    passage_id("norway.html", "Currency"), "currency", ("NOK", "EUR"), True
                ),
            ),
            aliases=(EntityAlias("gadget view", "Widget view", date(2025, 6, 10), "e2"),),
            entities=(("subject", "widgets"), ("plan", "Team"), ("feature", "Widget view")),
            groups={KEY: CanonicalGroup(GROUP, "widgets", "limit per team")},
        )
    )


@pytest.mark.django_db
def test_the_claim_layer_round_trips_through_the_store(stored: None) -> None:
    assert m.Claim.objects.count() == 2
    assert m.ChangeEvent.objects.count() == 2
    assert m.EnumerationClaim.objects.get().members == ["NOK", "EUR"]
    assert m.UnparsedEntry.objects.count() == 1
    alias = m.EntityAlias.objects.select_related("entity", "source_event").get()
    assert (alias.alias, alias.entity.canonical_name) == ("gadget view", "Widget view")
    assert alias.source_event is not None
    assert alias.source_event.kind == "renamed"
    assert m.Claim.objects.filter(verified=True, group_id=GROUP).count() == 2


@pytest.mark.django_db
def test_replacing_the_layer_removes_everything_derived_from_the_old_one(stored: None) -> None:
    BuildEvidenceGraph(DjangoEvidenceGraphRepository(), tau_margin=0.25, half_life_days=365).run()
    assert m.FactState.objects.exists()
    DjangoClaimLayerRepository().save_claim_layer(ClaimLayer((), (), (), (), (), (), {}))
    assert not m.Claim.objects.exists()
    assert not m.FactState.objects.exists()
    assert not m.Relation.objects.exists()


@pytest.mark.django_db
def test_the_graph_is_built_and_stored_from_the_database(stored: None) -> None:
    graph = BuildEvidenceGraph(
        DjangoEvidenceGraphRepository(), tau_margin=0.25, half_life_days=365
    ).run()
    assert graph.timeline_issues == ()

    fact = m.FactState.objects.get(canonical_key=KEY)
    assert fact.status == "resolved_by_changelog"
    assert fact.current_value_norm is not None
    assert fact.current_value_norm["text"] == "40"
    assert len(fact.winning_claims) == 1
    assert len(fact.superseded_claims) == 1

    relation = m.Relation.objects.get(relation_type="superseded_by")
    assert relation.src_claim.passage.document_id == "guide-early.md"
    assert relation.dst_event is not None

    early = m.Document.objects.get(doc_id="guide-early.md")
    assert early.inferred_date_upper_bound == date(2026, 2, 1)
    assert early.is_dated is False  # the stated date stays empty; only a bound is inferred
    assert early.staleness == 1.0
    assert m.ReliabilityStat.objects.filter(scope="doc_type").exists()


@pytest.mark.django_db
@pytest.mark.django_db
def test_rebuilding_the_graph_is_idempotent(stored: None) -> None:
    use_case = BuildEvidenceGraph(
        DjangoEvidenceGraphRepository(), tau_margin=0.25, half_life_days=365
    )
    use_case.run()
    states = sorted(m.FactState.objects.values_list("canonical_key", "status", "basis_text"))
    relations = m.Relation.objects.count()
    stats = m.ReliabilityStat.objects.count()
    use_case.run()
    assert (
        sorted(m.FactState.objects.values_list("canonical_key", "status", "basis_text")) == states
    )
    assert m.Relation.objects.count() == relations > 0
    assert m.ReliabilityStat.objects.count() == stats > 0


@pytest.mark.django_db
def test_the_snapshot_is_deterministic_and_complete(stored: None) -> None:
    BuildEvidenceGraph(DjangoEvidenceGraphRepository(), tau_margin=0.25, half_life_days=365).run()
    first = render_snapshot()
    assert render_snapshot() == first
    data = json.loads(first)
    assert {"documents", "claims", "events", "aliases", "fact_states", "quarantined"} <= set(data)
    assert len(data["documents"]) == 7
    assert [d["doc_id"] for d in data["documents"]] == sorted(
        d["doc_id"] for d in data["documents"]
    )
    assert "id" not in data["claims"][0]  # no database ids: the file is stable across rebuilds
    assert first.endswith("\n")


@pytest.mark.django_db
def test_the_source_quality_report_shows_the_learned_numbers(stored: None) -> None:
    graph = BuildEvidenceGraph(
        DjangoEvidenceGraphRepository(), tau_margin=0.25, half_life_days=365
    ).run()
    report = render_source_quality_report(graph)
    for heading in (
        "## Summary",
        "## Learned reliability by document type",
        "## Is the changelog a sound anchor?",
        "## Documents",
        "## Conflicts and how they were settled",
        "## Undated documents",
        "## Quarantined spans",
        "## Manual corrections",
    ):
        assert heading in report
    assert "guide-early.md: cannot be newer than 2026-02-01" in report
    assert "reference_article" in report
    assert "| guide.md |" in report
    assert "Note for AI" not in report  # a quarantined payload is described, never reproduced
