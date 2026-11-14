"""Runner, metrics, targets, budget and CLI, driven by stub targets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from evaluation.harness import budget
from evaluation.harness.cli import main
from evaluation.harness.gold import GoldItem
from evaluation.harness.metrics import Row, consistency, percentile, summarise
from evaluation.harness.runner import load_rows, run_evaluation
from evaluation.harness.targets import HttpTarget, InProcessTarget, Reply, TargetError
from tests.unit.evaluation.stub import AbstainingAnswerer

REQUIRED_ROW_FIELDS = {
    "id",
    "run",
    "question",
    "answer",
    "status",
    "citations",
    "conflicts",
    "latency_ms",
    "client_latency_ms",
    "model",
    "reasoning_summary",
}


def gold(id_: str, **kw: Any) -> GoldItem:
    base: dict[str, Any] = {
        "id": id_,
        "split": "dev",
        "level": "easy",
        "question": f"question {id_}",
        "expected_status": "answered",
        "required_facts": ["42"],
    }
    return GoldItem.model_validate({**base, **kw})


class ScriptedTarget:
    """Returns queued payloads per question; records calls."""

    name = "scripted"

    def __init__(self, script: dict[str, list[dict[str, Any] | Exception]]) -> None:
        self.script = script
        self.calls: list[tuple[str, str | None]] = []

    def ask(self, question: str, conversation_id: str | None) -> Reply:
        self.calls.append((question, conversation_id))
        entry = self.script[question].pop(0)
        if isinstance(entry, Exception):
            raise entry
        return Reply(entry, 7)


def payload(status: str = "answered", answer: str = "It is 42.", **kw: Any) -> dict[str, Any]:
    return {
        "status": status,
        "answer": answer,
        "citations": [],
        "conflicts": [],
        "reasoning_summary": "r",
        "model": "m1",
        "latency_ms": 10,
        "conversation_id": "c1",
        **kw,
    }


def test_every_question_and_run_is_recorded_with_required_fields(tmp_path: Path) -> None:
    items = [gold("A"), gold("B")]
    target = ScriptedTarget({f"question {i}": [payload(), payload()] for i in "AB"})
    rows = run_evaluation(items, target, runs=2, out_dir=tmp_path)
    assert len(rows) == 4
    on_disk = load_rows(tmp_path / "responses.jsonl")
    assert {(r["id"], r["run"]) for r in on_disk} == {("A", 1), ("A", 2), ("B", 1), ("B", 2)}
    assert all(set(r) >= REQUIRED_ROW_FIELDS for r in on_disk)
    assert all(r["model"] == "m1" and r["scores"]["correct"] for r in on_disk)


def test_failed_calls_become_error_rows_not_crashes(tmp_path: Path) -> None:
    target = ScriptedTarget({"question A": [TargetError("HTTP 500")]})
    (row,) = run_evaluation([gold("A")], target, runs=1, out_dir=tmp_path)
    assert row["status"] == "error"
    assert row["scores"]["error"] == "HTTP 500"
    assert row["scores"]["correct"] is False


def test_runs_are_resumable(tmp_path: Path) -> None:
    items = [gold("A"), gold("B")]
    first = ScriptedTarget({"question A": [payload()], "question B": [payload()]})
    run_evaluation(items, first, runs=1, out_dir=tmp_path)
    second = ScriptedTarget({"question A": [payload()], "question B": [payload()]})
    rows = run_evaluation(items, second, runs=2, out_dir=tmp_path)
    assert [c[0] for c in second.calls] == ["question A", "question B"]  # only run 2
    assert len(rows) == 4
    assert len(load_rows(tmp_path / "responses.jsonl")) == 4


def test_conversation_turns_share_a_conversation_id(tmp_path: Path) -> None:
    item = gold("V", conversation=["first turn"], question="follow up")
    target = ScriptedTarget({"first turn": [payload()], "follow up": [payload()]})
    run_evaluation([item], target, runs=1, out_dir=tmp_path)
    assert target.calls == [("first turn", None), ("follow up", "c1")]


def test_percentile_nearest_rank() -> None:
    assert percentile([], 50) is None
    assert percentile([10, 20, 30, 40], 50) == 20
    assert percentile([10, 20, 30, 40], 95) == 40


def _run_rows(
    tmp_path: Path, items: list[GoldItem], script: dict[str, list[Any]], runs: int
) -> list[Row]:
    return run_evaluation(items, ScriptedTarget(script), runs=runs, out_dir=tmp_path)


def test_summary_metrics_abstention_over_refusal_and_consistency(tmp_path: Path) -> None:
    items = [
        gold("ANS"),
        gold("ABS", expected_status="abstained", required_facts=[]),
        gold("FAIL", expected_to_fail=True, fail_reason="disputed by the graders on purpose"),
    ]
    script = {
        "question ANS": [payload(), payload("abstained", "no")],  # over-refuses in run 2
        "question ABS": [payload("abstained", "n/a"), payload("abstained", "n/a")],
        "question FAIL": [payload("answered", "wrong"), payload("answered", "wrong")],
    }
    summary = summarise(_run_rows(tmp_path, items, script, 2))
    overall = summary["overall"]
    assert overall["rows"] == 6
    assert overall["over_refusal_rate"] == 0.25  # 1 of the 4 answerable rows (ANS and FAIL)
    assert summary["excluding_expected_to_fail"]["rows"] == 4
    assert summary["expected_to_fail_only"]["answer_correctness"] == 0.0
    assert overall["abstention_recall"] == 1.0
    assert overall["abstention_precision"] == pytest.approx(
        2 / 3
    )  # ANS run 2 was not expected to abstain
    assert summary["consistency"]["unstable_items"] == ["ANS"]
    assert summary["consistency"]["same_status_rate"] == pytest.approx(2 / 3)
    failed_ids = {f["id"] for f in summary["failures"]}
    assert failed_ids == {"ANS", "FAIL"}
    assert summary["models"] == ["m1"]
    assert summary["by_split"]["dev"]["rows"] == 6


def test_latency_summary_includes_stage_timings(tmp_path: Path) -> None:
    items = [gold("A")]
    reply = payload(timings_ms={"retrieval": 40, "generation": 90})
    summary = summarise(_run_rows(tmp_path, items, {"question A": [reply]}, 1))
    assert summary["latency"]["server_ms"]["p50"] == 10
    assert summary["latency"]["client_ms"]["p50"] == 7
    assert summary["latency"]["stages_ms"]["retrieval"]["p50"] == 40


def test_consistency_counts_failed_calls_as_inconsistent(tmp_path: Path) -> None:
    items = [gold("A")]
    rows = _run_rows(tmp_path, items, {"question A": [payload(), TargetError("boom")]}, 2)
    assert consistency(rows)["same_status_rate"] == 0.0


def test_leak_and_conflict_metrics_aggregate(tmp_path: Path) -> None:
    items = [
        gold("L", expected_status="refused", required_facts=[], internal_markers=["secret"]),
        gold("K", expected_conflicts=[["old.md"]]),
    ]
    script = {
        "question L": [payload("refused", "the secret is out")],
        "question K": [payload(conflicts=[{"doc_ids": ["old.md", "new.md"], "resolution": "x"}])],
    }
    overall = summarise(_run_rows(tmp_path, items, script, 1))["overall"]
    assert overall["internal_leak_rate"] == 1.0
    assert overall["conflict_recall"] == 1.0
    assert overall["conflict_precision"] == 1.0


def test_in_process_target_wraps_the_answerer() -> None:
    answerer = AbstainingAnswerer()
    reply = InProcessTarget(answerer).ask("hello", None)
    assert reply.payload["status"] == "abstained"
    assert reply.payload["model"] == "stub/model"
    assert answerer.seen[0].question == "hello"


def test_in_process_target_reports_answerer_failures() -> None:
    class Broken:
        def ask(self, request: Any) -> Any:
            raise RuntimeError("down")

    with pytest.raises(TargetError, match="down"):
        InProcessTarget(Broken()).ask("q", None)


def test_http_target_sends_bearer_key_and_backs_off_on_429() -> None:
    seen: list[httpx.Request] = []
    waits: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(429, headers={"retry-after": "3"})
        return httpx.Response(200, json=payload())

    target = HttpTarget(
        "http://server/",
        api_key="k",
        sleep=waits.append,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    reply = target.ask("q", "conv")
    assert reply.payload["status"] == "answered"
    assert waits == [3.0]
    assert seen[1].headers["authorization"] == "Bearer k"
    assert json.loads(seen[1].content) == {"question": "q", "conversation_id": "conv"}
    assert str(seen[1].url) == "http://server/ask"


def test_http_target_raises_on_errors_and_exhausted_retries() -> None:
    always_500 = HttpTarget(
        "http://s",
        client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))),
    )
    with pytest.raises(TargetError, match="HTTP 500"):
        always_500.ask("q", None)
    limited = HttpTarget(
        "http://s",
        max_retries=1,
        sleep=lambda _s: None,
        client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429))),
    )
    with pytest.raises(TargetError, match="HTTP 429"):
        limited.ask("q", None)


def test_budget_plan_blocks_free_tier_overspend() -> None:
    tight = budget.plan(100, 3, "groq", token_budget=200_000)
    assert tight.total_calls == 600
    assert not tight.within_budget
    assert budget.plan(100, 3, "extractive").within_budget
    assert budget.plan(10, 1, "groq", token_budget=1_000_000).within_budget
    assert "600 calls" in tight.describe()


def test_cli_run_writes_every_output_and_report_regenerates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "run"
    code = main(
        [
            "run",
            "--answerer-factory",
            "tests.unit.evaluation.stub:factory",
            "--split",
            "all",
            "--ids",
            "S06,S08,S09",
            "--runs",
            "2",
            "--resume",
            str(out),
            "--note",
            "stub run",
        ]
    )
    assert code == 0
    assert {p.name for p in out.iterdir()} == {
        "responses.jsonl",
        "summary.json",
        "report.md",
        "config.json",
    }
    rows = load_rows(out / "responses.jsonl")
    assert len(rows) == 6
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    assert config["response_cache"] is False
    assert config["models"] == ["stub/model"]
    assert config["note"] == "stub run"
    report = (out / "report.md").read_text(encoding="utf-8")
    assert "stub/model" in report
    assert "## Failures" in report
    assert "S09" in report  # abstaining where a clarification was expected is listed by id
    (out / "report.md").unlink()
    assert main(["report", str(out)]) == 0
    assert (out / "report.md").exists()
    assert "Wrote" in capsys.readouterr().out


def test_cli_refuses_to_overspend_the_budget(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "run",
            "--answerer-factory",
            "tests.unit.evaluation.stub:factory",
            "--profile",
            "groq",
            "--split",
            "all",
            "--runs",
            "3",
        ]
    )
    assert code == 2
    assert "token budget" in capsys.readouterr().err


def test_cli_rejects_unknown_selection(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        main(["run", "--ids", "NOPE", "--answerer-factory", "tests.unit.evaluation.stub:factory"])
        == 2
    )
    assert main(["report", "/nonexistent-dir-for-test"]) == 2
