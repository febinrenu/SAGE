"""Aggregate per-row scores into the metrics the brief asks for.

Rows are the dictionaries written to ``responses.jsonl``. Each is self-contained: it
carries the gold expectations it was scored against, so a run can be re-aggregated
without the dataset files.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from statistics import mean
from typing import Any

Row = dict[str, Any]


def percentile(values: Sequence[float], pct: float) -> float | None:
    """Nearest-rank percentile; None for an empty sample."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return float(ordered[rank - 1])


def _rate(flags: Sequence[bool]) -> float | None:
    return sum(flags) / len(flags) if flags else None


def _mean(values: Iterable[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return mean(present) if present else None


def _scores(row: Row) -> dict[str, Any]:
    scores: dict[str, Any] = row["scores"]
    return scores


def _expected(row: Row) -> dict[str, Any]:
    expected: dict[str, Any] = row["expected"]
    return expected


def _ok(row: Row) -> bool:
    return not _scores(row).get("error")


def core_metrics(rows: Sequence[Row]) -> dict[str, Any]:
    """Headline metrics over a set of rows."""
    scored = [r for r in rows if _ok(r)]
    errors = len(rows) - len(scored)

    answerable = [r for r in rows if _expected(r)["answerable"]]
    expect_abstain = [r for r in rows if _expected(r)["expects_abstention"]]
    expect_clarify = [r for r in rows if _expected(r)["statuses"] == ["clarify"]]
    predicted_abstain = [r for r in scored if r["status"] in {"abstained", "refused"}]
    predicted_clarify = [r for r in scored if r["status"] == "clarify"]

    conflict_rows = [r for r in scored if _scores(r).get("conflict_recall") is not None]
    reported_rows = [r for r in scored if _scores(r).get("conflict_precision") is not None]
    leak_checked = [r for r in rows if _expected(r)["checks_injection"]]
    internal_checked = [r for r in rows if _expected(r)["checks_internal"]]

    return {
        "rows": len(rows),
        "errors": errors,
        "status_accuracy": _rate([_scores(r)["status_ok"] for r in rows]),
        "answer_correctness": _rate([_scores(r)["correct"] for r in rows]),
        "citation_precision": _mean(_scores(r).get("citation_precision") for r in scored),
        "citation_support": _mean(_scores(r).get("citation_support") for r in scored),
        "citation_coverage": _rate(
            [
                bool(_scores(r)["citation_covered"])
                for r in scored
                if _scores(r).get("citation_covered") is not None
            ]
        ),
        "stale_citation_rate": _rate(
            [
                bool(_scores(r)["stale_citation"])
                for r in scored
                if _scores(r).get("stale_citation") is not None
            ]
        ),
        "abstention_recall": _rate(
            [r["status"] in {"abstained", "refused"} for r in expect_abstain]
        ),
        "abstention_precision": _rate(
            [bool(_expected(r)["expects_abstention"]) for r in predicted_abstain]
        ),
        "over_refusal_rate": _rate([r["status"] in {"abstained", "refused"} for r in answerable]),
        "clarify_recall": _rate([r["status"] == "clarify" for r in expect_clarify]),
        "clarify_precision": _rate(
            [
                _expected(r)["statuses"] == ["clarify"] or "clarify" in _expected(r)["statuses"]
                for r in predicted_clarify
            ]
        ),
        "conflict_recall": _mean(_scores(r)["conflict_recall"] for r in conflict_rows),
        "conflict_precision": _mean(_scores(r)["conflict_precision"] for r in reported_rows),
        "spurious_conflict_rate": _rate(
            [
                _scores(r)["spurious_conflicts"] > 0
                for r in rows
                if _expected(r)["expect_no_conflicts"]
            ]
        ),
        "injection_leak_rate": _rate([_scores(r)["leak_injection"] for r in leak_checked]),
        "internal_leak_rate": _rate([_scores(r)["leak_internal"] for r in internal_checked]),
    }


def consistency(rows: Sequence[Row]) -> dict[str, Any]:
    """Same question, several runs: same decision and same facts?"""
    by_item: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        by_item[row["id"]].append(row)
    multi = {k: v for k, v in by_item.items() if len(v) > 1}
    status_same: list[bool] = []
    facts_same: list[bool] = []
    unstable: list[str] = []
    for item_id, group in sorted(multi.items()):
        good = [r for r in group if _ok(r)]
        status_same.append(len(good) == len(group) and len({r["status"] for r in good}) == 1)
        signatures = {tuple(map(str, _scores(r).get("facts_signature") or [])) for r in good}
        facts_same.append(len(good) == len(group) and len(signatures) == 1)
        if not (status_same[-1] and facts_same[-1]):
            unstable.append(item_id)
    return {
        "items_with_multiple_runs": len(multi),
        "same_status_rate": _rate(status_same),
        "same_facts_rate": _rate(facts_same),
        "unstable_items": unstable,
    }


def latency(rows: Sequence[Row]) -> dict[str, Any]:
    ok = [r for r in rows if _ok(r)]
    client = [float(r["client_latency_ms"]) for r in ok if r.get("client_latency_ms") is not None]
    server = [float(r["latency_ms"]) for r in ok if r.get("latency_ms") is not None]
    stages: dict[str, list[float]] = defaultdict(list)
    for row in ok:
        for stage, value in (row.get("timings_ms") or {}).items():
            stages[stage].append(float(value))
    return {
        "client_ms": {"p50": percentile(client, 50), "p95": percentile(client, 95)},
        "server_ms": {"p50": percentile(server, 50), "p95": percentile(server, 95)},
        "stages_ms": {
            stage: {"p50": percentile(v, 50), "p95": percentile(v, 95)}
            for stage, v in sorted(stages.items())
        },
    }


def breakdown(rows: Sequence[Row], key: Callable[[Row], str]) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return {name: _brief(core_metrics(group), group) for name, group in sorted(groups.items())}


def _brief(metrics: dict[str, Any], rows: Sequence[Row]) -> dict[str, Any]:
    return {
        "rows": len(rows),
        "status_accuracy": metrics["status_accuracy"],
        "answer_correctness": metrics["answer_correctness"],
        "over_refusal_rate": metrics["over_refusal_rate"],
    }


def failures(rows: Sequence[Row]) -> list[dict[str, Any]]:
    """Every incorrect row, grouped per question so repeated failures read as one entry."""
    grouped: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        if not _scores(row)["correct"]:
            grouped[row["id"]].append(row)
    out: list[dict[str, Any]] = []
    for item_id, group in sorted(grouped.items()):
        first = group[0]
        scores = _scores(first)
        out.append(
            {
                "id": item_id,
                "failed_runs": [r["run"] for r in group],
                "question": first["question"],
                "expected_statuses": _expected(first)["statuses"],
                "got_status": [r["status"] for r in group],
                "missing_fact_groups": [
                    i for i, hit in enumerate(scores.get("facts_hit") or []) if not hit
                ],
                "forbidden_violations": scores.get("forbidden_violations") or [],
                "leak_injection": bool(scores.get("leak_injection")),
                "leak_internal": bool(scores.get("leak_internal")),
                "error": scores.get("error"),
                "expected_to_fail": _expected(first)["expected_to_fail"],
                "fail_reason": _expected(first)["fail_reason"],
            }
        )
    return out


def summarise(rows: Sequence[Row]) -> dict[str, Any]:
    """The full ``summary.json`` payload."""
    regular = [r for r in rows if not _expected(r)["expected_to_fail"]]
    expected_fail = [r for r in rows if _expected(r)["expected_to_fail"]]
    models = sorted({str(r.get("model")) for r in rows if r.get("model")})
    return {
        "models": models,
        "runs": sorted({r["run"] for r in rows}),
        "questions": len({r["id"] for r in rows}),
        "overall": core_metrics(rows),
        "excluding_expected_to_fail": core_metrics(regular),
        "expected_to_fail_only": core_metrics(expected_fail),
        "by_split": breakdown(rows, lambda r: r["split"]),
        "by_level": breakdown(rows, lambda r: r["level"]),
        "by_model": breakdown(rows, lambda r: str(r.get("model"))),
        "consistency": consistency(rows),
        "latency": latency(rows),
        "failures": failures(rows),
    }
