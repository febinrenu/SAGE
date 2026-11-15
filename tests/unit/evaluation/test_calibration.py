"""Calibration maths, the dev/test discipline and the diagram."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from evaluation.harness import calibration as cal
from evaluation.harness.cli import main


def row(split: str, score: float, correct: bool, **factors: float) -> dict[str, Any]:
    return {
        "id": f"{split}-{score}-{correct}",
        "split": split,
        "confidence": {"score": score, "factors": factors},
        "scores": {"correct": correct, "error": None},
    }


def synthetic(split: str, n: int, seed: int, informative: bool = True) -> list[dict[str, Any]]:
    """Rows whose correctness depends on the score (or not, when ``informative`` is False)."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        score = rng.random()
        probability = score if informative else 0.5
        out.append(row(split, round(score, 3), rng.random() < probability))
    return out


def test_auroc_extremes_and_ties() -> None:
    y = np.array([1.0, 1.0, 0.0, 0.0])
    assert cal.auroc(np.array([0.9, 0.8, 0.2, 0.1]), y) == 1.0
    assert cal.auroc(np.array([0.1, 0.2, 0.8, 0.9]), y) == 0.0
    assert cal.auroc(np.array([0.5, 0.5, 0.5, 0.5]), y) == 0.5
    assert cal.auroc(np.array([0.5, 0.6]), np.array([1.0, 1.0])) is None


def test_brier_and_ece_for_known_cases() -> None:
    p = np.array([1.0, 1.0, 0.0, 0.0])
    y = np.array([1.0, 1.0, 0.0, 0.0])
    assert cal.brier(p, y) == 0.0
    assert cal.ece(p, y) == 0.0
    overconfident = np.array([0.9, 0.9, 0.9, 0.9])
    half = np.array([1.0, 0.0, 1.0, 0.0])
    assert cal.ece(overconfident, half) == pytest.approx(0.4)
    assert cal.brier(overconfident, half) == pytest.approx((0.01 + 0.81) / 2)


def test_reliability_bins_cover_the_top_edge_and_skip_empty_bins() -> None:
    p = np.array([0.05, 0.95, 1.0])
    bins = cal.reliability_bins(p, np.array([0.0, 1.0, 1.0]))
    assert [b["count"] for b in bins] == [1.0, 2.0]
    assert bins[-1]["accuracy"] == 1.0


def test_the_calibrator_learns_a_signal_that_is_there() -> None:
    train = synthetic("dev", 400, seed=1)
    model = cal.fit(train)
    assert model is not None
    low, high = model.predict([row("t", 0.05, True), row("t", 0.95, True)])
    assert high > low + 0.5


def test_calibrating_an_overconfident_signal_reduces_its_error() -> None:
    rng = random.Random(3)
    rows = []
    for split in ("dev", "test"):
        for _ in range(300):
            score = rng.uniform(0.8, 1.0)  # always claims high confidence
            rows.append(row(split, score, rng.random() < 0.55))  # but is right 55% of the time
    result = cal.analyse(rows)
    assert result["calibrated"]["ece"] < result["raw"]["ece"]
    assert result["raw"]["ece"] > 0.25


def test_the_calibrator_never_sees_the_test_rows() -> None:
    dev = synthetic("dev", 120, seed=5)
    test_a = synthetic("test", 80, seed=6)
    test_b = [
        dict(r, scores={"correct": not r["scores"]["correct"], "error": None}) for r in test_a
    ]
    assert cal.analyse([*dev, *test_a])["calibrator"] == cal.analyse([*dev, *test_b])["calibrator"]


def test_an_uninformative_signal_is_called_weak() -> None:
    rows = [*synthetic("dev", 300, 7, informative=False), *synthetic("test", 300, 8, False)]
    result = cal.analyse(rows)
    assert "weak predictor" in result["verdict"]
    assert 0.4 < result["calibrated"]["auroc"] < 0.6


def test_an_informative_signal_is_called_good_with_its_evidence() -> None:
    rows = [*synthetic("dev", 400, 9), *synthetic("test", 400, 10)]
    verdict = cal.analyse(rows)["verdict"]
    assert "AUROC" in verdict
    assert "weak" not in verdict


def test_too_little_data_is_reported_instead_of_fitted() -> None:
    result = cal.analyse(synthetic("dev", 5, 1) + synthetic("test", 5, 2))
    assert result["calibrator"] is None
    assert "Not enough" in result["verdict"]
    all_correct = [row("dev", 0.5, True) for _ in range(40)] + synthetic("test", 10, 3)
    assert cal.analyse(all_correct)["calibrator"] is None


def test_rows_without_a_signal_or_with_failed_calls_are_ignored() -> None:
    rows = [
        {"split": "dev", "scores": {"correct": True, "error": None}},
        {**row("dev", 0.5, True), "scores": {"correct": False, "error": "HTTP 500"}},
        row("dev", 0.5, True),
    ]
    assert len(cal.usable(rows)) == 1


def test_factors_become_features_in_a_stable_order() -> None:
    rows = [row("dev", 0.5, True, zeta=1.0, alpha=2.0), row("dev", 0.4, False, alpha=0.0)]
    assert cal.feature_names(rows) == ("score", "alpha", "zeta")
    assert cal.fit(rows) is None  # still too few rows to fit


def test_factors_improve_the_fit_when_they_carry_the_signal() -> None:
    rng = random.Random(11)
    rows = []
    for split in ("dev", "test"):
        for _ in range(300):
            hidden = rng.random() < 0.5
            rows.append(row(split, rng.random(), hidden, margin=1.0 if hidden else 0.0))
    assert cal.analyse(rows)["calibrated"]["auroc"] > 0.95
    assert cal.analyse(rows)["raw"]["auroc"] < 0.65


def test_the_diagram_is_valid_svg_with_a_bar_per_bin() -> None:
    bins = cal.reliability_bins(np.array([0.1, 0.5, 0.9]), np.array([0.0, 1.0, 1.0]))
    svg = cal.diagram_svg(bins, "Test")
    assert svg.startswith("<svg")
    assert svg.endswith("</svg>")
    assert svg.count("<title>") == len(bins)
    import xml.etree.ElementTree as ET

    ET.fromstring(svg)  # noqa: S314 - parses the SVG this test just generated


def test_the_cli_writes_json_markdown_and_diagram(tmp_path: Path, capsys: Any) -> None:
    rows = [*synthetic("dev", 120, 1), *synthetic("test", 120, 2)]
    (tmp_path / "responses.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows), encoding="utf-8"
    )
    assert main(["calibrate", str(tmp_path)]) == 0
    assert {p.name for p in tmp_path.iterdir()} >= {
        "calibration.json",
        "calibration.md",
        "reliability.svg",
    }
    text = (tmp_path / "calibration.md").read_text(encoding="utf-8")
    assert "never saw" in text
    assert "reliability.svg" in text
    assert "AUROC" in capsys.readouterr().out
    assert main(["calibrate", str(tmp_path / "nowhere")]) == 2


def test_the_method_is_chosen_on_dev_and_every_candidate_is_reported() -> None:
    dev = synthetic("dev", 200, seed=21)
    test_a = synthetic("test", 100, seed=22)
    test_b = [
        dict(r, scores={"correct": not r["scores"]["correct"], "error": None}) for r in test_a
    ]
    first, second = cal.analyse([*dev, *test_a]), cal.analyse([*dev, *test_b])
    assert first["method"] == second["method"]  # the test outcomes never decide it
    assert set(first["candidates"]) == set(cal.METHODS)
    assert all(c["dev_cv_brier"] is not None for c in first["candidates"].values())
    assert all(c["test"]["rows"] == 100 for c in first["candidates"].values())
    assert "chosen on dev" in first["verdict"]


def test_cross_validation_keeps_a_question_on_one_side() -> None:
    # Two runs of each question with opposite outcomes: a fold that split them would leak.
    rows = []
    for i in range(30):
        rows.append({**row("dev", 0.9, True), "id": f"q{i}"})
        rows.append({**row("dev", 0.9, i % 3 == 0), "id": f"q{i}"})
    assert cal.cross_validated_brier(rows, "raw") is not None
    assert cal.cross_validated_brier(rows[:6], "raw") is None  # too few questions to fold
