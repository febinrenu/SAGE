"""Rescoring finished runs against revised labels, without calling a model again."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from evaluation.harness.cli import main
from evaluation.harness.runner import load_rows


def dataset(directory: Path, expected: str) -> None:
    directory.mkdir(exist_ok=True)
    entry = {
        "id": "Q1",
        "split": "dev",
        "level": "easy",
        "question": "What is the refund window for cryptocurrency payments?",
        "expected_status": expected,
    }
    (directory / "g.yaml").write_text(yaml.safe_dump([entry]), encoding="utf-8")


def run(tmp_path: Path) -> Path:
    out = tmp_path / "run"
    args = [
        "run",
        "--answerer-factory",
        "tests.unit.evaluation.stub:factory",
        "--datasets",
        str(tmp_path / "ds"),
        "--split",
        "all",
        "--runs",
        "2",
        "--resume",
        str(out),
    ]
    assert main(args) == 0
    return out


def test_a_revised_label_changes_the_score_but_never_the_response(tmp_path: Path) -> None:
    dataset(tmp_path / "ds", "abstained")
    out = run(tmp_path)
    before = load_rows(out / "responses.jsonl")
    assert all(r["scores"]["correct"] for r in before)

    dataset(tmp_path / "ds", "answered")  # the label was wrong
    assert main(["rescore", str(out), "--datasets", str(tmp_path / "ds")]) == 0
    after = load_rows(out / "responses.jsonl")

    assert not any(r["scores"]["correct"] for r in after)
    for old, new in zip(before, after, strict=True):
        assert (new["answer"], new["status"], new["model"], new["citations"]) == (
            old["answer"],
            old["status"],
            old["model"],
            old["citations"],
        )
        assert new["expected"]["statuses"] == ["answered"]


def test_the_rescore_is_recorded_in_the_run_config_and_report(tmp_path: Path) -> None:
    dataset(tmp_path / "ds", "abstained")
    out = run(tmp_path)
    dataset(tmp_path / "ds", "answered")
    main(["rescore", str(out), "--datasets", str(tmp_path / "ds")])
    config: dict[str, Any] = json.loads((out / "config.json").read_text(encoding="utf-8"))
    assert config["rescored"]["rows_whose_correctness_changed"] == 2
    assert "only the gold labels" in config["rescored"]["note"]
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["overall"]["answer_correctness"] == 0.0


def test_an_unchanged_label_changes_nothing(tmp_path: Path, capsys: Any) -> None:
    dataset(tmp_path / "ds", "abstained")
    out = run(tmp_path)
    main(["rescore", str(out), "--datasets", str(tmp_path / "ds")])
    assert "correctness changed on 0" in capsys.readouterr().out


def test_questions_no_longer_in_the_datasets_are_kept_and_reported(tmp_path: Path) -> None:
    dataset(tmp_path / "ds", "abstained")
    out = run(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    entry = {
        "id": "Q2",
        "split": "dev",
        "level": "easy",
        "question": "x",
        "expected_status": "answered",
    }
    (other / "g.yaml").write_text(yaml.safe_dump([entry]), encoding="utf-8")
    assert main(["rescore", str(out), "--datasets", str(other)]) == 0
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    assert config["rescored"]["ids_not_in_datasets"] == ["Q1"]
    assert all(r["scores"]["correct"] for r in load_rows(out / "responses.jsonl"))


def test_an_empty_run_directory_is_an_error(tmp_path: Path) -> None:
    assert main(["rescore", str(tmp_path)]) == 2
