"""Run comparison table, built from real harness output on stub targets."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from evaluation.harness.cli import main


def run(tmp_path: Path, name: str, corpus: str | None = None) -> Path:
    out = tmp_path / name
    args = [
        "run",
        "--answerer-factory",
        "tests.unit.evaluation.stub:factory",
        "--split",
        "all",
        "--ids",
        "S06,S09",
        "--runs",
        "2",
        "--resume",
        str(out),
    ]
    assert main(args) == 0
    if corpus:
        config = out / "config.json"
        text = config.read_text(encoding="utf-8")
        config.write_text(
            text.replace('"corpus_hash": "', f'"corpus_hash": "{corpus}'), encoding="utf-8"
        )
    return out


def test_two_runs_appear_side_by_side(tmp_path: Path, capsys: Any) -> None:
    first, second = run(tmp_path, "run-a"), run(tmp_path, "run-b")
    table = tmp_path / "table.md"
    assert main(["compare", str(first), str(second), "--out", str(table)]) == 0
    text = table.read_text(encoding="utf-8")
    assert "run-a" in text
    assert "run-b" in text
    assert "`stub/model`" in text
    assert text.count("## ") == 2  # with and without the expected-to-fail questions
    assert "Warning" not in text
    assert "Run comparison" in capsys.readouterr().out


def test_different_corpus_hashes_are_flagged(tmp_path: Path) -> None:
    first, second = run(tmp_path, "run-a", "aaaa"), run(tmp_path, "run-b", "bbbb")
    table = tmp_path / "t.md"
    main(["compare", str(first), str(second), "--out", str(table)])
    assert "different corpus hashes" in table.read_text(encoding="utf-8")


def test_a_directory_without_a_summary_is_an_error(tmp_path: Path, capsys: Any) -> None:
    assert main(["compare", str(tmp_path)]) == 2
    assert "No summary.json" in capsys.readouterr().err
