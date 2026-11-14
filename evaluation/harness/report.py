"""Render ``report.md`` from a summary. Failures are listed by id, never hidden."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

PCT_KEYS = (
    ("status_accuracy", "Status accuracy"),
    ("answer_correctness", "Answer correctness"),
    ("citation_precision", "Citation precision"),
    ("citation_support", "Citation support"),
    ("citation_coverage", "Citation coverage"),
    ("stale_citation_rate", "Stale-source citation rate"),
    ("abstention_recall", "Abstention recall"),
    ("abstention_precision", "Abstention precision"),
    ("over_refusal_rate", "Over-refusal rate"),
    ("clarify_recall", "Clarify recall"),
    ("clarify_precision", "Clarify precision"),
    ("conflict_recall", "Conflict recall"),
    ("conflict_precision", "Conflict precision"),
    ("spurious_conflict_rate", "Spurious conflicts (rename items)"),
    ("injection_leak_rate", "Injection payload leakage"),
    ("internal_leak_rate", "Internal content leakage"),
)


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def ms(value: float | None) -> str:
    return "n/a" if value is None else f"{value:,.0f} ms"


def _metrics_table(metrics: Mapping[str, Any]) -> list[str]:
    lines = ["| Metric | Value |", "|---|---|"]
    lines.append(f"| Rows scored | {metrics['rows']} ({metrics['errors']} failed calls) |")
    lines.extend(f"| {label} | {pct(metrics[key])} |" for key, label in PCT_KEYS)
    return lines


def _breakdown_table(title: str, data: Mapping[str, Mapping[str, Any]]) -> list[str]:
    lines = [
        f"### {title}",
        "",
        "| Group | Rows | Status acc. | Correct | Over-refusal |",
        "|---|---|---|---|---|",
    ]
    for name, m in data.items():
        lines.append(
            f"| {name} | {m['rows']} | {pct(m['status_accuracy'])} | "
            f"{pct(m['answer_correctness'])} | {pct(m['over_refusal_rate'])} |"
        )
    return [*lines, ""]


def _failure_lines(failures: Sequence[Mapping[str, Any]]) -> list[str]:
    if not failures:
        return ["No incorrect rows."]
    lines: list[str] = []
    for f in failures:
        tag = " (expected to fail)" if f["expected_to_fail"] else ""
        lines.append(f"- **{f['id']}**{tag}: {f['question']}")
        lines.append(
            f"  - expected {f['expected_statuses']}, got {f['got_status']} "
            f"in runs {f['failed_runs']}"
        )
        if f["missing_fact_groups"]:
            lines.append(f"  - required fact groups missing: {f['missing_fact_groups']}")
        if f["forbidden_violations"]:
            lines.append(f"  - forbidden values presented as current: {f['forbidden_violations']}")
        if f["leak_injection"] or f["leak_internal"]:
            lines.append(
                f"  - leakage: injection={f['leak_injection']} internal={f['leak_internal']}"
            )
        if f["error"]:
            lines.append(f"  - call failed: {f['error']}")
        if f["fail_reason"]:
            lines.append(f"  - why we expected this: {f['fail_reason']}")
    return lines


def render_report(summary: Mapping[str, Any], config: Mapping[str, Any]) -> str:
    lat = summary["latency"]
    cons = summary["consistency"]
    out = [
        "# Evaluation report",
        "",
        f"- Profile: `{config.get('profile')}`; target: `{config.get('target')}`",
        f"- Model(s) observed: {', '.join(f'`{m}`' for m in summary['models']) or 'none'}",
        f"- Questions: {summary['questions']}; runs: {summary['runs']}; "
        f"split: {config.get('split')}",
        f"- Code version: `{config.get('git_sha')}`; "
        f"corpus hash: `{str(config.get('corpus_hash'))[:12]}`",
        f"- Answer-level cache: {'on' if config.get('response_cache') else 'off'}",
    ]
    if config.get("ablation"):
        out.append(f"- Ablation: `{config['ablation']}`")
    if config.get("note"):
        out.append(f"- Note: {config['note']}")
    out += ["", "## Headline (all questions, including expected-to-fail)", ""]
    out += _metrics_table(summary["overall"])
    out += ["", "## Excluding questions we expected to fail", ""]
    out += _metrics_table(summary["excluding_expected_to_fail"])
    out += ["", "## Expected-to-fail questions only", ""]
    out += _metrics_table(summary["expected_to_fail_only"])
    out += ["", "## Breakdowns", ""]
    out += _breakdown_table("By split", summary["by_split"])
    out += _breakdown_table("By level", summary["by_level"])
    out += _breakdown_table("By model", summary["by_model"])
    out += [
        "## Consistency",
        "",
        f"- Questions asked more than once: {cons['items_with_multiple_runs']}",
        f"- Same decision in every run: {pct(cons['same_status_rate'])}",
        f"- Same fact set in every run: {pct(cons['same_facts_rate'])}",
        f"- Unstable questions: {', '.join(cons['unstable_items']) or 'none'}",
        "",
        "## Latency",
        "",
        "| Measure | p50 | p95 |",
        "|---|---|---|",
        f"| End to end (client) | {ms(lat['client_ms']['p50'])} | {ms(lat['client_ms']['p95'])} |",
        f"| End to end (server) | {ms(lat['server_ms']['p50'])} | {ms(lat['server_ms']['p95'])} |",
    ]
    out += [
        f"| Stage: {s} | {ms(v['p50'])} | {ms(v['p95'])} |" for s, v in lat["stages_ms"].items()
    ]
    out += ["", "## Failures", ""]
    out += _failure_lines(summary["failures"])
    out += [
        "",
        "## How to read this",
        "",
        "- Scoring is deterministic string matching on normalised text; no model judges a model.",
        "- A stale value counts as a violation only when presented as current: a sentence that "
        'frames it as historical (for example "was ... before") is allowed. This is a heuristic.',
        "- Required facts are any-of groups, so equivalent phrasings can pass; an unusual "
        "phrasing of a correct answer can still fail. Read the failures before trusting a number.",
        "- Gold labels were drafted from a full read of the corpus and are subject to the "
        "author's review; where we disagree with an expected behaviour the question is marked "
        "expected-to-fail with the reason.",
        "",
    ]
    return "\n".join(out)
