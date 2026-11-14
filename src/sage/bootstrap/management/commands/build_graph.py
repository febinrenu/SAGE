"""Judge every claim against the timeline, resolve each key, and write the CP1 artefacts."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from sage.bootstrap.container import build_container, build_evidence_graph
from sage.infrastructure.reporting.snapshot import render_snapshot
from sage.infrastructure.reporting.source_quality import render_source_quality_report


class Command(BaseCommand):
    help = "Build relations, reliability and fact states, then export the snapshot and report."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--no-export", action="store_true", help="Do not write data/derived files."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        container = build_container(settings.SAGE_CONFIG_PATH)
        graph = build_evidence_graph(container).run()

        statuses = Counter(s.status.value for s in graph.fact_states)
        relations = Counter(r.relation_type.value for r in graph.relations)
        agree, keyed = graph.corroboration
        self.stdout.write(f"fact_states: {len(graph.fact_states)} {dict(sorted(statuses.items()))}")
        self.stdout.write(f"relations: {dict(sorted(relations.items()))}")
        self.stdout.write(f"conflicts: {len(graph.conflicts)}")
        self.stdout.write(f"timeline_issues: {len(graph.timeline_issues)}")
        self.stdout.write(f"timeline_corroboration: {agree}/{keyed}")
        bounds = sum(1 for u in graph.doc_updates.values() if u.inferred_upper_bound)
        self.stdout.write(f"inferred_upper_bounds: {bounds}")

        if not options["no_export"]:
            out: Path = settings.SAGE_DERIVED_DIR
            out.mkdir(parents=True, exist_ok=True)
            (out / "kb_snapshot.json").write_text(render_snapshot(), encoding="utf-8", newline="\n")
            (out / "source_quality_report.md").write_text(
                render_source_quality_report(graph), encoding="utf-8", newline="\n"
            )
            self.stdout.write(f"wrote {out / 'kb_snapshot.json'}")
            self.stdout.write(f"wrote {out / 'source_quality_report.md'}")
