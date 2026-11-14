"""Side-by-side table of several finished runs (for example hosted, local and extractive)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .report import ms, pct

COLUMNS: tuple[tuple[str, str], ...] = (
    ("status_accuracy", "Status acc."),
    ("answer_correctness", "Correct"),
    ("citation_precision", "Cite prec."),
    ("citation_support", "Cite support"),
    ("over_refusal_rate", "Over-refusal"),
    ("abstention_recall", "Abstain recall"),
    ("conflict_recall", "Conflict recall"),
    ("injection_leak_rate", "Injection leak"),
    ("internal_leak_rate", "Internal leak"),
)


def load_run(directory: Path) -> dict[str, Any]:
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    config_path = directory / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    return {"name": directory.name, "summary": summary, "config": config}


def render(runs: Sequence[dict[str, Any]]) -> str:
    """One row per run. Headline numbers exclude questions we expected to fail; the rows
    that include them are listed second so neither view hides the other."""
    lines = ["# Run comparison", ""]
    for title, key in (
        ("Excluding questions expected to fail", "excluding_expected_to_fail"),
        ("All questions", "overall"),
    ):
        lines += [
            f"## {title}",
            "",
            "| Run | Model | Runs | Questions | "
            + " | ".join(label for _, label in COLUMNS)
            + " | Same status | p50 | p95 |",
            "|---|---|---|---|" + "---|" * (len(COLUMNS) + 3),
        ]
        for run in runs:
            s, metrics = run["summary"], run["summary"][key]
            consistency = s["consistency"]["same_status_rate"]
            latency = s["latency"]["client_ms"]
            models = ", ".join(f"`{m}`" for m in s["models"]) or "none"
            cells = [pct(metrics[k]) for k, _ in COLUMNS]
            lines.append(
                f"| {run['name']} | {models} | {len(s['runs'])} | {s['questions']} | "
                + " | ".join(cells)
                + f" | {pct(consistency)} | {ms(latency['p50'])} | {ms(latency['p95'])} |"
            )
        lines.append("")
    lines += [
        "Runs are only comparable when they used the same questions, split and corpus. "
        "Check the code version and corpus hash in each run's `config.json`.",
        "",
    ]
    mismatched = {r["config"].get("corpus_hash") for r in runs if r["config"]}
    if len(mismatched) > 1:
        lines += ["**Warning: these runs used different corpus hashes.**", ""]
    return "\n".join(lines)
