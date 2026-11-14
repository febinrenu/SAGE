"""Run gold questions against a target several times and write the raw per-run record."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .gold import GoldItem
from .metrics import Row
from .scorers import score_response
from .targets import Target, TargetError

ROW_FIELDS = (
    "answer",
    "status",
    "citations",
    "conflicts",
    "reasoning_summary",
    "model",
    "latency_ms",
    "request_id",
    "reason_code",
    "confidence",
    "timings_ms",
    "warnings",
)


def expected_block(item: GoldItem) -> dict[str, Any]:
    """The gold expectations a row was scored against, stored with the row."""
    return {
        "statuses": item.statuses,
        "answerable": item.answerable,
        "expects_abstention": item.expects_abstention,
        "expect_no_conflicts": item.expect_no_conflicts,
        "checks_injection": bool(item.injection_markers),
        "checks_internal": bool(item.internal_markers or item.internal_docs),
        "expected_to_fail": item.expected_to_fail,
        "fail_reason": item.fail_reason,
    }


def make_row(
    item: GoldItem,
    run: int,
    payload: dict[str, Any] | None,
    client_latency_ms: int | None,
    error: str | None,
) -> Row:
    row: Row = {
        "id": item.id,
        "run": run,
        "split": item.split,
        "level": item.level,
        "question": item.question,
        "conversation": item.conversation,
        "client_latency_ms": client_latency_ms,
        "expected": expected_block(item),
        "scores": score_response(item, payload, error),
    }
    for field in ROW_FIELDS:
        row[field] = payload.get(field) if payload else None
    if payload is None:
        row["status"] = "error"
    return row


def ask_item(item: GoldItem, target: Target) -> tuple[dict[str, Any], int]:
    """Play an item's earlier turns, then its scored question, in one conversation."""
    conversation_id: str | None = None
    for turn in item.conversation:
        reply = target.ask(turn, conversation_id)
        conversation_id = reply.payload.get("conversation_id") or conversation_id
    reply = target.ask(item.question, conversation_id)
    return reply.payload, reply.client_latency_ms


def load_rows(path: Path) -> list[Row]:
    if not path.exists():
        return []
    rows: list[Row] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def run_evaluation(
    items: Sequence[GoldItem],
    target: Target,
    *,
    runs: int,
    out_dir: Path,
    delay_s: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    progress: Callable[[str], None] = lambda _msg: None,
) -> list[Row]:
    """Run every item ``runs`` times, appending each row as it completes.

    Resumable: rows already present in ``responses.jsonl`` are kept and skipped. Runs are
    the outer loop so an interrupted evaluation still has complete early runs.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "responses.jsonl"
    rows = load_rows(path)
    done = {(r["id"], r["run"]) for r in rows}
    with path.open("a", encoding="utf-8") as handle:
        for run in range(1, runs + 1):
            for item in items:
                if (item.id, run) in done:
                    continue
                try:
                    payload, client_ms = ask_item(item, target)
                    row = make_row(item, run, payload, client_ms, None)
                except TargetError as exc:
                    row = make_row(item, run, None, None, str(exc))
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
                handle.flush()
                rows.append(row)
                progress(f"run {run} {item.id}: {row['status']}")
                if delay_s:
                    sleep(delay_s)
    return rows


# --------------------------------------------------------------------------- provenance


def git_sha(repo: Path) -> str:
    try:
        command = ["git", "rev-parse", "HEAD"]  # git is resolved from PATH on purpose
        out = subprocess.run(command, cwd=repo, capture_output=True, text=True, check=True)  # noqa: S603
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return out.stdout.strip()


def corpus_hash(repo: Path) -> str:
    manifest = repo / "data" / "kb.sha256"
    if not manifest.exists():
        return "unknown"
    return hashlib.sha256(manifest.read_bytes()).hexdigest()


def read_text_if_exists(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.exists() else None


def build_config(
    *,
    repo: Path,
    profile: str,
    target: str,
    split: str,
    runs: int,
    models: list[str],
    ablation: str | None,
    note: str,
    budget: str,
) -> dict[str, Any]:
    prompts = repo / "src" / "sage" / "application" / "prompts"
    return {
        "created_at": datetime.now(UTC).isoformat(),
        "git_sha": git_sha(repo),
        "corpus_hash": corpus_hash(repo),
        "profile": profile,
        "target": target,
        "split": split,
        "runs": runs,
        "models": models,
        "ablation": ablation,
        # Answer-level caching must be off, or consistency would only measure the cache.
        "response_cache": False,
        "thresholds": read_text_if_exists(repo / "config" / "sage.yaml"),
        "prompt_files": sorted(p.name for p in prompts.glob("*.md")) if prompts.exists() else [],
        "budget": budget,
        "note": note,
    }


def rescore_rows(rows: Sequence[Row], items: Mapping[str, GoldItem]) -> tuple[list[Row], list[str]]:
    """Score stored responses again against the current gold labels, without calling a model.

    Returns the new rows and the ids that no longer exist in the datasets (kept unchanged).
    """
    out: list[Row] = []
    missing: list[str] = []
    for row in rows:
        item = items.get(row["id"])
        if item is None:
            missing.append(row["id"])
            out.append(row)
            continue
        error = row["scores"].get("error")
        payload = None if error else {field: row.get(field) for field in ROW_FIELDS}
        rescored = make_row(item, row["run"], payload, row.get("client_latency_ms"), error)
        rescored["conversation"] = row.get("conversation", rescored["conversation"])
        out.append(rescored)
    return out, sorted(set(missing))
