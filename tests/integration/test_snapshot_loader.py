"""The snapshot reloads into an identical evidence store without a model or a key."""

from __future__ import annotations

import json
from typing import Any

import pytest

from sage.application.understanding.build_graph import BuildEvidenceGraph
from sage.infrastructure.persistence import models as m
from sage.infrastructure.persistence.repositories import (
    DjangoClaimLayerRepository,
    DjangoEvidenceGraphRepository,
)
from sage.infrastructure.reporting.snapshot import render_snapshot
from sage.infrastructure.reporting.snapshot_loader import (
    SnapshotError,
    claim_layer_from_snapshot,
    document_types,
    status_mismatches,
)
from tests.integration.test_graph_store import stored  # noqa: F401  (a fixture)


def build() -> BuildEvidenceGraph:
    return BuildEvidenceGraph(DjangoEvidenceGraphRepository(), tau_margin=0.25, half_life_days=365)


@pytest.fixture
def snapshot(stored: None) -> dict[str, Any]:  # noqa: F811
    build().run()
    data: dict[str, Any] = json.loads(render_snapshot())
    return data


@pytest.mark.django_db
def test_the_layer_parsed_from_a_snapshot_matches_what_was_exported(
    snapshot: dict[str, Any],
) -> None:
    layer = claim_layer_from_snapshot(snapshot)
    assert len(layer.claims) == len(snapshot["claims"]) == 2
    assert len(layer.events) == len(snapshot["events"]) == 2
    assert [a.alias for a in layer.aliases] == ["gadget view"]
    assert layer.enumerations[0].members == ("NOK", "EUR")
    assert len(layer.unparsed) == 1
    assert {c.canonical_key for c in layer.claims} == {"key-widgets-limit"}
    assert layer.groups["key-widgets-limit"].group_id == "grp-widgets"
    assert ("plan", "Team") in layer.entities
    assert ("entity", "Widget view") in layer.entities  # alias targets are entities too


@pytest.mark.django_db
def test_values_round_trip_exactly_including_numbers_and_dates(snapshot: dict[str, Any]) -> None:
    layer = claim_layer_from_snapshot(snapshot)
    original = {c.passage_id: c for c in m.Claim.objects.all()}
    for claim in layer.claims:
        stored_row = original[claim.passage_id]
        assert claim.value_text == stored_row.value_text
        assert claim.asserted_at == stored_row.asserted_at
        assert str(claim.value.number) == stored_row.value_norm["number"]
    event = next(e for e in layer.events if e.kind.value == "changed")
    assert str(event.new_value.number) == "40"  # type: ignore[union-attr]


@pytest.mark.django_db
def test_reloading_the_snapshot_reproduces_every_fact_state(snapshot: dict[str, Any]) -> None:
    before = sorted(m.FactState.objects.values_list("canonical_key", "status", "basis_text"))
    DjangoClaimLayerRepository().save_claim_layer(claim_layer_from_snapshot(snapshot))
    assert not m.FactState.objects.exists()  # the old derived layer is gone
    graph = build().run()
    recomputed = {s.canonical_key: s.status.value for s in graph.fact_states}
    assert status_mismatches(snapshot, recomputed) == []
    after = sorted(m.FactState.objects.values_list("canonical_key", "status", "basis_text"))
    assert after == before


@pytest.mark.django_db
def test_a_changed_status_is_reported_as_a_mismatch(snapshot: dict[str, Any]) -> None:
    key = snapshot["fact_states"][0]["canonical_key"]
    mismatches = status_mismatches(snapshot, {key: "unresolved"})
    assert (key, snapshot["fact_states"][0]["status"], "unresolved") in mismatches
    missing = status_mismatches(snapshot, {})
    assert len(missing) == len(snapshot["fact_states"])
    assert all(actual == "missing" for _, _, actual in missing)


@pytest.mark.django_db
def test_document_types_are_read_with_their_confidence_and_rationale(
    snapshot: dict[str, Any],
) -> None:
    types = document_types(snapshot)
    assert set(types) == set(m.Document.objects.values_list("doc_id", flat=True))
    kind, confidence, rationale = types["changes.md"]
    assert kind == "changelog"
    assert 0 < confidence <= 1
    assert rationale


@pytest.mark.django_db
def test_an_unsupported_snapshot_version_is_refused(snapshot: dict[str, Any]) -> None:
    with pytest.raises(SnapshotError, match="version"):
        claim_layer_from_snapshot({**snapshot, "version": 99})


@pytest.mark.django_db
def test_the_committed_snapshot_is_loadable_and_self_consistent() -> None:
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "data" / "derived" / "kb_snapshot.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    layer = claim_layer_from_snapshot(data)
    assert len(layer.claims) == len(data["claims"]) > 400
    assert len(layer.events) == len(data["events"]) > 20
    assert all(c.canonical_key and c.group_id for c in layer.claims)
    assert {d["audience"] for d in data["documents"]} == {"public", "internal"}
