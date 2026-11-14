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

from sage.application.ports import QuestionAnswerer

from . import budget
from .ablations import AnswererFactory, configuration
from .gold import load_datasets
from .metrics import Row, summarise
from .report import render_report
from .runner import build_config, load_rows, run_evaluation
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
    return container.answerer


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

    rep = sub.add_parser("report", help="re-aggregate a run directory")
    rep.add_argument("run_dir", type=Path)
    return parser


def _make_target(args: argparse.Namespace) -> Target:
    if args.http:
        return HttpTarget.from_env(args.http, args.api_key_env)
    factory = load_factory(args.answerer_factory)
    ablation = configuration(args.ablation) if args.ablation else {}
    return InProcessTarget(factory(ablation))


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


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return cmd_run(args) if args.command == "run" else cmd_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
