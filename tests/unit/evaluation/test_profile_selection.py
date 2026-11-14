"""--profile must select the provider, not just label the run."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from evaluation.harness.cli import main, profile_mismatch


def test_a_real_profile_with_only_non_model_answers_is_flagged() -> None:
    message = profile_mismatch("groq", ["rule-based", "extractive-fallback"])
    assert message is not None
    assert "no language model answered" in message


def test_the_extractive_profile_and_real_models_are_not_flagged() -> None:
    assert profile_mismatch("extractive", ["extractive-fallback"]) is None
    assert profile_mismatch("groq", ["openai/gpt-oss-120b", "rule-based"]) is None
    assert profile_mismatch("groq", []) is None


def test_run_sets_the_answer_profile_before_the_answerer_is_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SAGE_ANSWER_LLM_PROFILE", raising=False)
    monkeypatch.delenv("SAGE_LLM_PROFILE", raising=False)
    seen: dict[str, Any] = {}

    def factory(config: Any) -> Any:
        seen["profile"] = os.environ.get("SAGE_ANSWER_LLM_PROFILE")
        from tests.unit.evaluation.stub import AbstainingAnswerer

        return AbstainingAnswerer()

    monkeypatch.setattr("evaluation.harness.cli.load_factory", lambda spec: factory)
    args = [
        "run",
        "--profile",
        "groq",
        "--split",
        "all",
        "--ids",
        "S06",
        "--runs",
        "1",
        "--resume",
        str(tmp_path / "run"),
    ]
    assert main(args) == 0
    assert seen["profile"] == "groq"


def test_a_mislabelled_run_prints_a_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from sage.domain.answers import AskResult
    from tests.unit.evaluation.stub import AbstainingAnswerer

    class RuleBased(AbstainingAnswerer):
        def ask(self, request: Any) -> AskResult:
            return replace(super().ask(request), model="rule-based")

    monkeypatch.setattr("evaluation.harness.cli.load_factory", lambda spec: lambda cfg: RuleBased())
    args = [
        "run",
        "--profile",
        "groq",
        "--split",
        "all",
        "--ids",
        "S06",
        "--runs",
        "1",
        "--resume",
        str(tmp_path / "run"),
        "--force",
    ]
    assert main(args) == 0
    assert "no language model answered" in capsys.readouterr().err
