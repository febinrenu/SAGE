"""Reproduce the whole evidence store from the committed snapshot. Needs no API key."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from sage.application.ingestion.pipeline import IngestCorpus
from sage.bootstrap.container import build_container, build_evidence_graph, build_understanding
from sage.infrastructure.corpus import DirectoryCorpusReader
from sage.infrastructure.persistence import models as m
from sage.infrastructure.reporting.snapshot_loader import (
    SnapshotError,
    claim_layer_from_snapshot,
    document_types,
    status_mismatches,
)


class Command(BaseCommand):
    help = (
        "Ingest the knowledge base, rebuild the model-free understanding, load the claim layer "
        "from the snapshot and recompute the evidence graph, then check it matches the snapshot."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--snapshot", type=Path, default=None)
        parser.add_argument("--kb-dir", type=Path, default=None)

    def handle(self, *args: Any, **options: Any) -> None:
        snapshot_path: Path = options["snapshot"] or settings.SAGE_DERIVED_DIR / "kb_snapshot.json"
        kb_dir: Path = options["kb_dir"] or settings.SAGE_KB_DIR
        if not snapshot_path.is_file():
            raise CommandError(f"Snapshot not found: {snapshot_path}")
        data = json.loads(snapshot_path.read_text(encoding="utf-8"))

        container = build_container(settings.SAGE_CONFIG_PATH)
        if container.parser is None or container.documents is None or container.claim_layer is None:
            raise CommandError("The container is missing its repositories.")

        report = IngestCorpus(
            DirectoryCorpusReader(kb_dir), container.parser, container.documents, container.clock
        ).run()
        if report.failed:
            raise CommandError(f"{len(report.failed)} document(s) failed to parse")
        self.stdout.write(f"ingested {report.total} documents ({report.created} new)")

        self._check_corpus(data)
        use_case, _ = build_understanding(container, profile=None, use_llm=False)
        understanding = use_case.run()
        self.stdout.write(f"understanding: {understanding.documents} documents, no model used")
        self._apply_document_types(data)

        try:
            layer = claim_layer_from_snapshot(data)
            self._check_passages(layer)
        except SnapshotError as exc:
            raise CommandError(str(exc)) from exc
        container.claim_layer.save_claim_layer(layer)
        self.stdout.write(
            f"claim layer: {len(layer.claims)} claims, {len(layer.events)} events, "
            f"{len(layer.aliases)} aliases"
        )

        graph = build_evidence_graph(container).run()
        recomputed = {s.canonical_key: s.status.value for s in graph.fact_states}
        mismatches = status_mismatches(data, recomputed)
        self.stdout.write(
            f"fact states: {len(graph.fact_states)} recomputed; "
            f"{len(mismatches)} differ from the snapshot"
        )
        for key, expected, actual in mismatches[:10]:
            self.stdout.write(
                self.style.WARNING(f"  {key}: snapshot {expected}, recomputed {actual}")
            )
        if mismatches:
            raise CommandError("the recomputed graph does not reproduce the snapshot")

    def _check_corpus(self, data: dict[str, Any]) -> None:
        stored = dict(m.Document.objects.values_list("doc_id", "content_hash"))
        for doc in data["documents"]:
            if stored.get(doc["doc_id"]) != doc["content_hash"]:
                raise CommandError(
                    f"{doc['doc_id']} differs from the corpus the snapshot was built from"
                )

    def _apply_document_types(self, data: dict[str, Any]) -> None:
        for doc_id, (kind, confidence, rationale) in document_types(data).items():
            m.Document.objects.filter(doc_id=doc_id).update(
                doc_type=kind, doc_type_conf=confidence, doc_type_rationale=rationale
            )

    def _check_passages(self, layer: Any) -> None:
        known = set(m.Passage.objects.values_list("passage_id", flat=True))
        missing = {c.passage_id for c in layer.claims} | {e.passage_id for e in layer.events}
        missing -= known
        if missing:
            raise SnapshotError(f"snapshot cites passages that do not exist: {sorted(missing)[:5]}")
