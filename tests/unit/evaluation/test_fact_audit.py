"""The fact-layer audit, on a synthetic snapshot."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from evaluation.harness.cli import main
from evaluation.harness.fact_audit import audit, render
from evaluation.harness.gold import GoldItem


def claim(passage: str, key: str | None) -> dict[str, Any]:
    return {"passage_id": passage, "canonical_key": key}


def fact(key: str, status: str, subject: str, attribute: str) -> dict[str, str]:
    return {"canonical_key": key, "status": status, "subject": subject, "attribute": attribute}


SNAPSHOT: dict[str, Any] = {
    "documents": [
        {"doc_id": "new.md"},
        {"doc_id": "old.md"},
        {"doc_id": "lonely.md"},
        {"doc_id": "empty.md"},
        {"doc_id": "log.md"},
        {"doc_id": "secret.txt", "audience": "internal"},
    ],
    "claims": [
        claim("new.md#p001", "k1"),
        claim("old.md#p001", "k1"),  # same key as the current page: recognised
        claim("lonely.md#p001", "k2"),  # stands alone: not recognised
    ],
    "events": [{"passage_id": "log.md#p001"}],
    "fact_states": [
        {
            "canonical_key": "k1",
            "status": "resolved_by_changelog",
            "subject": "a",
            "attribute": "b",
        },
        {"canonical_key": "k2", "status": "single_source", "subject": "c", "attribute": "d"},
        {"canonical_key": "k3", "status": "unresolved", "subject": "e", "attribute": "f"},
    ],
}


def gold(id_: str, *groups: list[str]) -> GoldItem:
    return GoldItem.model_validate(
        {
            "id": id_,
            "split": "dev",
            "level": "easy",
            "question": "q",
            "expected_status": "answered",
            "expected_conflicts": list(groups),
        }
    )


def test_recognition_counts_documents_whose_claims_share_a_conflicted_fact() -> None:
    result = audit(SNAPSHOT, [gold("A", ["old.md"]), gold("B", ["lonely.md", "old.md"])])
    assert result["documents_expected_in_conflict"] == 2
    assert result["documents_recognised"] == 1
    assert result["recognition_rate"] == 0.5
    assert result["unrecognised_documents"] == ["lonely.md"]
    assert result["unrecognised_by_question"] == {"B": ["lonely.md"]}


def test_a_document_with_no_claims_is_not_recognised() -> None:
    result = audit(SNAPSHOT, [gold("A", ["empty.md"])])
    assert result["recognition_rate"] == 0.0


def test_zero_claim_list_skips_internal_documents_and_event_sources() -> None:
    result = audit(SNAPSHOT, [])
    assert result["zero_claim_documents"] == ["empty.md"]
    assert result["recognition_rate"] is None
    assert result["unresolved_facts"] == ["e / f"]


def test_render_lists_misses_and_unresolved_facts() -> None:
    text = render(audit(SNAPSHOT, [gold("B", ["lonely.md"])]))
    assert "B: lonely.md" in text
    assert "e / f" in text
    assert "0%" in text


def test_cli_threshold_sets_the_exit_code(tmp_path: Path, capsys: Any) -> None:
    snapshot = tmp_path / "snap.json"
    snapshot.write_text(json.dumps(SNAPSHOT), encoding="utf-8")
    datasets = tmp_path / "ds"
    datasets.mkdir()
    entry = gold("A", ["lonely.md"]).model_dump(exclude_defaults=True)
    (datasets / "g.yaml").write_text(json.dumps([entry]), encoding="utf-8")  # JSON is valid YAML
    args = ["audit-facts", "--snapshot", str(snapshot), "--datasets", str(datasets)]
    assert main(args) == 0
    assert main([*args, "--min-rate", "0.5"]) == 1
    assert "Fact-layer audit" in capsys.readouterr().out


def test_the_committed_snapshot_can_be_audited() -> None:
    root = Path(__file__).resolve().parents[3]
    from evaluation.harness.fact_audit import load_snapshot
    from evaluation.harness.gold import load_datasets

    result = audit(
        load_snapshot(root / "data" / "derived" / "kb_snapshot.json"),
        load_datasets(root / "evaluation" / "datasets"),
    )
    assert result["documents_expected_in_conflict"] >= 20
    assert 0.0 <= result["recognition_rate"] <= 1.0
