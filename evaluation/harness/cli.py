"""Command line: ``python -m evaluation.harness run ...`` and ``... report <run dir>``."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sage.application.answering.knowledge import Knowledge
from sage.application.answering.orchestrator import AnswerQuestion
from sage.application.ports import QuestionAnswerer, Retriever

from . import budget, calibration, compare
from .ablations import RETRIEVAL_ONLY, AnswererFactory, configuration, without_evidence_graph
from .fact_audit import audit, load_snapshot
from .fact_audit import render as render_audit
from .gold import load_datasets
from .metrics import Row, summarise
from .report import pct, render_report
from .retrieval_eval import run_probes
from .retrieval_eval import summarise as summarise_retrieval
from .runner import build_config, git_sha, load_rows, rescore_rows, run_evaluation
from .targets import HttpTarget, InProcessTarget, Target

REPO = Path(__file__).resolve().parents[2]
DATASETS = REPO / "evaluation" / "datasets"
RESULTS = REPO / "evaluation" / "results"
SCRATCH = RESULTS / "_scratch"


def default_answerer_factory(config: Mapping[str, Any]) -> QuestionAnswerer:
    """Build the real pipeline from the composition root (Django must be set up first)."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    import django

    django.setup()
    from django.conf import settings

    from sage.bootstrap.container import build_container, get_container, set_container

    container = get_container()
    if container is None:
        container = build_container(settings.SAGE_CONFIG_PATH)
        set_container(container)
    if container.answerer is None:
        raise SystemExit(
            "The answering pipeline is not wired into the container yet. "
            "Use --http against a running server, or --answerer-factory module:function."
        )
    if config.get("evidence_graph", True):
        return container.answerer
    # Answer again with the fact layer taken away; built once, from the same stored evidence.
    full = container.answerer
    if not isinstance(full, AnswerQuestion):
        raise SystemExit("The no-evidence-graph ablation needs the in-process answering pipeline.")
    resolution = container.config.resolution
    stripped: list[Knowledge] = []

    def knowledge() -> Knowledge:
        if not stripped:
            stripped.append(
                without_evidence_graph(
                    full.knowledge(),
                    tau_margin=resolution.tau_margin,
                    half_life_days=resolution.recency_half_life_days,
                )
            )
        return stripped[0]

    return full.with_knowledge(knowledge)


def load_factory(spec: str | None) -> AnswererFactory:
    if not spec:
        return default_answerer_factory
    module_name, _, attr = spec.partition(":")
    if not attr:
        raise SystemExit("--answerer-factory must look like package.module:function")
    factory: AnswererFactory = getattr(importlib.import_module(module_name), attr)
    return factory


def write_outputs(out_dir: Path, rows: list[Row], config: dict[str, Any]) -> dict[str, Any]:
    summary = summarise(rows)
    config = {**config, "models": summary["models"]}
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8"
    )
    (out_dir / "config.json").write_text(
        json.dumps(config, indent=2, sort_keys=True), encoding="utf-8"
    )
    (out_dir / "report.md").write_text(render_report(summary, config), encoding="utf-8")
    return summary


RETRIEVAL_ABLATIONS = ("hybrid", "bm25-only", "dense-only", "hybrid+rerank")


def retriever_for(ablation: str) -> Retriever:
    """The real retrieval service over the stored public passages, for one ablation."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    import django

    django.setup()
    from django.conf import settings

    from sage.bootstrap.config import load_config
    from sage.bootstrap.retrieval import build_retrieval
    from sage.infrastructure.cache.content_cache import FileContentCache
    from sage.infrastructure.embeddings.cached import CachedEmbedder
    from sage.infrastructure.embeddings.fastembed_embedder import FastembedEmbedder
    from sage.infrastructure.embeddings.fastembed_reranker import FastembedCrossEncoder
    from sage.infrastructure.persistence.contextual_source import DjangoContextualPassageSource

    setting = configuration(ablation)
    config = load_config(settings.SAGE_CONFIG_PATH)
    cache = FileContentCache(settings.BASE_DIR / "data" / "derived" / "cache")
    return build_retrieval(
        DjangoContextualPassageSource(),
        CachedEmbedder(FastembedEmbedder(), cache),
        candidate_k=config.retrieval.candidate_k,
        rrf_k=config.retrieval.rrf_k,
        use_lexical=setting["use_lexical"],
        use_dense=setting["use_dense"],
        cross_encoder=FastembedCrossEncoder() if setting["rerank"] else None,
    )


def _ms(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1f} ms"


def render_retrieval_report(results: dict[str, dict[str, Any]], note: str) -> str:
    lines = ["# Retrieval ablation", ""]
    if note:
        lines += [f"{note}", ""]
    lines += [
        "| Configuration | k | Recall@k | Source coverage | Stale + current both | MRR "
        "| p50 | p95 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, r in results.items():
        mrr = "n/a" if r["mean_reciprocal_rank"] is None else f"{r['mean_reciprocal_rank']:.3f}"
        lines.append(
            f"| {name} | {r['k']} | {pct(r['recall_at_k'])} | {pct(r['mean_source_coverage'])} | "
            f"{pct(r['stale_and_current_both_retrieved'])} | {mrr} | "
            f"{_ms(r['latency_ms']['p50'])} | {_ms(r['latency_ms']['p95'])} |"
        )
    unstable = {n: r["unstable"] for n, r in results.items() if r["unstable"]}
    lines += [
        "",
        "Ordering is deterministic: "
        + (
            "yes, every repeated query returned the same passages."
            if not unstable
            else f"NO: {unstable}"
        ),
    ]
    lines += ["", "## Misses (no required source in the top k)", ""]
    for name, r in results.items():
        lines.append(f"- **{name}**: {', '.join(r['misses']) or 'none'}")
    lines += ["", "## Questions missing a current or a superseded source", ""]
    for name, r in results.items():
        lines.append(f"- **{name}**: {', '.join(r['missing_a_version']) or 'none'}")
    lines += [
        "",
        "Recall is whether any required source document appears among the passages returned. "
        "Source coverage is the share of all acceptable sources returned. Gold labels are "
        "drafts subject to review, so a miss can be a labelling problem as well as a "
        "retrieval one.",
        "",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="evaluation.harness", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the gold questions and write results")
    run.add_argument("--profile", default="extractive", help="provider profile (recorded)")
    run.add_argument("--runs", type=int, default=3)
    run.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    run.add_argument("--ids", default="", help="comma-separated question ids")
    run.add_argument("--datasets", type=Path, default=DATASETS)
    run.add_argument("--http", default=None, help="base URL of a running server")
    run.add_argument("--api-key-env", default=None, help="env var holding the bearer key")
    run.add_argument("--answerer-factory", default=None, help="module:function for in-process runs")
    run.add_argument("--ablation", default=None)
    run.add_argument("--delay", type=float, default=0.0, help="seconds between requests")
    run.add_argument("--token-budget", type=float, default=None)
    run.add_argument("--force", action="store_true", help="run even if over the token budget")
    run.add_argument(
        "--final", action="store_true", help="write under results/ instead of _scratch/"
    )
    run.add_argument("--resume", type=Path, default=None, help="continue an existing run directory")
    run.add_argument(
        "--note", default="", help="free text, for example free-tier limits that applied"
    )

    ret = sub.add_parser("retrieval", help="retrieval-only recall for each ablation")
    ret.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    ret.add_argument("--k", type=int, default=12, help="passages per question (pack size)")
    ret.add_argument("--ablations", default=",".join(RETRIEVAL_ABLATIONS))
    ret.add_argument("--datasets", type=Path, default=DATASETS)
    ret.add_argument(
        "--out", type=Path, default=None, help="directory for report.md and summary.json"
    )
    ret.add_argument("--note", default="")

    aud = sub.add_parser(
        "audit-facts", help="check the understanding snapshot against the gold set"
    )
    aud.add_argument(
        "--snapshot", type=Path, default=REPO / "data" / "derived" / "kb_snapshot.json"
    )
    aud.add_argument("--datasets", type=Path, default=DATASETS)
    aud.add_argument("--min-rate", type=float, default=None, help="exit 1 below this rate")

    cmp_ = sub.add_parser("compare", help="side-by-side table of finished runs")
    cmp_.add_argument("run_dirs", type=Path, nargs="+")
    cmp_.add_argument("--out", type=Path, default=None, help="write the table to this file")

    cal = sub.add_parser("calibrate", help="fit confidence on dev rows, judge it on test rows")
    cal.add_argument("run_dir", type=Path, help="a run that covers both splits (--split all)")

    rsc = sub.add_parser("rescore", help="score a finished run again against the current labels")
    rsc.add_argument("run_dir", type=Path)
    rsc.add_argument("--datasets", type=Path, default=DATASETS)

    rep = sub.add_parser("report", help="re-aggregate a run directory")
    rep.add_argument("run_dir", type=Path)
    return parser


def _make_target(args: argparse.Namespace) -> Target:
    if args.http:
        return HttpTarget.from_env(args.http, args.api_key_env)
    # The answering provider is chosen by environment variable when the container is built, so
    # the requested profile must be set before that, or --profile would only label the run.
    os.environ["SAGE_ANSWER_LLM_PROFILE"] = args.profile
    os.environ["SAGE_LLM_PROFILE"] = args.profile
    if args.ablation in RETRIEVAL_ONLY:
        raise SystemExit(
            f"--ablation {args.ablation} changes retrieval only; "
            "measure it with the retrieval command."
        )
    factory = load_factory(args.answerer_factory)
    ablation = configuration(args.ablation) if args.ablation else {}
    return InProcessTarget(factory(ablation))


def profile_mismatch(profile: str, models: list[str]) -> str | None:
    """A warning when a run labelled with a real model profile only saw non-model answers."""
    non_model = {"extractive-fallback", "rule-based"}
    if profile == "extractive" or not models or set(models) - non_model:
        return None
    return (
        f"Profile {profile!r} was requested but every response came from "
        f"{', '.join(sorted(models))}: no language model answered. Check the provider keys."
    )


def cmd_run(args: argparse.Namespace) -> int:
    ids = {i.strip() for i in args.ids.split(",") if i.strip()} or None
    items = load_datasets(args.datasets, split=args.split, ids=ids)
    if not items:
        print("No questions selected.", file=sys.stderr)
        return 2

    plan = budget.plan(len(items), args.runs, args.profile, token_budget=args.token_budget)
    print(plan.describe())
    if not plan.within_budget and not args.force:
        print("Over the token budget. Reduce --runs/--split or pass --force.", file=sys.stderr)
        return 2

    target = _make_target(args)
    if args.resume:
        out_dir = args.resume
    else:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        suffix = f"_{args.ablation}" if args.ablation else ""
        out_dir = (RESULTS if args.final else SCRATCH) / f"{stamp}_{args.profile}{suffix}"
    rows = run_evaluation(
        items, target, runs=args.runs, out_dir=out_dir, delay_s=args.delay, progress=print
    )
    config = build_config(
        repo=REPO,
        profile=args.profile,
        target=target.name,
        split=args.split,
        runs=args.runs,
        models=[],
        ablation=args.ablation,
        note=args.note,
        budget=plan.describe(),
    )
    summary = write_outputs(out_dir, rows, config)
    overall = summary["overall"]
    warning = profile_mismatch(args.profile, summary["models"])
    if warning:
        print(f"WARNING: {warning}", file=sys.stderr)
    print(f"\nWrote {out_dir}")
    print(
        f"status accuracy {overall['status_accuracy']:.1%}, "
        f"correct {overall['answer_correctness']:.1%}, "
        f"consistency {summary['consistency']['same_status_rate']}"
    )
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    rows = load_rows(args.run_dir / "responses.jsonl")
    if not rows:
        print("No rows found.", file=sys.stderr)
        return 2
    config_path = args.run_dir / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    write_outputs(args.run_dir, rows, config)
    print(f"Rewrote summary.json and report.md in {args.run_dir}")
    return 0


def cmd_retrieval(args: argparse.Namespace) -> int:
    items = load_datasets(args.datasets, split=args.split)
    names = [n.strip() for n in args.ablations.split(",") if n.strip()]
    results: dict[str, dict[str, Any]] = {}
    for name in names:
        retriever = retriever_for(name)
        results[name] = summarise_retrieval(run_probes(items, retriever, args.k), args.k)
        print(
            f"{name}: recall@{args.k} {pct(results[name]['recall_at_k'])}, "
            f"stale+current {pct(results[name]['stale_and_current_both_retrieved'])}"
        )
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "retrieval_summary.json").write_text(
            json.dumps(results, indent=2, sort_keys=True), encoding="utf-8"
        )
        (args.out / "retrieval_report.md").write_text(
            render_retrieval_report(results, args.note), encoding="utf-8"
        )
        print(f"Wrote {args.out}")
    return 0


def cmd_rescore(args: argparse.Namespace) -> int:
    path = args.run_dir / "responses.jsonl"
    rows = load_rows(path)
    if not rows:
        print("No rows found.", file=sys.stderr)
        return 2
    items = {i.id: i for i in load_datasets(args.datasets)}
    rescored, missing = rescore_rows(rows, items)
    changed = sum(
        a["scores"]["correct"] != b["scores"]["correct"]
        for a, b in zip(rows, rescored, strict=True)
    )
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rescored),
        encoding="utf-8",
    )
    config_path = args.run_dir / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    config["rescored"] = {
        "git_sha": git_sha(REPO),
        "rows_whose_correctness_changed": changed,
        "ids_not_in_datasets": missing,
        "note": "responses are unchanged; only the gold labels or the scorer changed",
    }
    write_outputs(args.run_dir, rescored, config)
    print(f"Rescored {len(rows)} rows; correctness changed on {changed}.")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    missing = [d for d in args.run_dirs if not (d / "summary.json").exists()]
    if missing:
        print(f"No summary.json in: {', '.join(map(str, missing))}", file=sys.stderr)
        return 2
    table = compare.render([compare.load_run(d) for d in args.run_dirs])
    if args.out:
        args.out.write_text(table, encoding="utf-8")
    print(table)
    return 0


def cmd_calibrate(args: argparse.Namespace) -> int:
    rows = load_rows(args.run_dir / "responses.jsonl")
    if not rows:
        print("No rows found.", file=sys.stderr)
        return 2
    result = calibration.analyse(rows)
    chosen = result.get("calibrated") or result.get("raw")
    diagram = "reliability.svg" if chosen and chosen["bins"] else None
    if diagram and chosen:
        (args.run_dir / diagram).write_text(
            calibration.diagram_svg(chosen["bins"]), encoding="utf-8"
        )
    (args.run_dir / "calibration.json").write_text(
        json.dumps(result, indent=2, sort_keys=True), encoding="utf-8"
    )
    (args.run_dir / "calibration.md").write_text(
        calibration.render(result, diagram), encoding="utf-8"
    )
    print(result["verdict"])
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    result = audit(load_snapshot(args.snapshot), load_datasets(args.datasets))
    print(render_audit(result))
    rate = result["recognition_rate"]
    if args.min_rate is not None and (rate is None or rate < args.min_rate):
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "audit-facts":
        return cmd_audit(args)
    if args.command == "calibrate":
        return cmd_calibrate(args)
    if args.command == "compare":
        return cmd_compare(args)
    if args.command == "rescore":
        return cmd_rescore(args)
    if args.command == "run":
        return cmd_run(args)
    if args.command == "retrieval":
        return cmd_retrieval(args)
    return cmd_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
