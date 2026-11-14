"""Parse the knowledge base into documents and passages (idempotent, incremental)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from sage.application.ingestion.pipeline import IngestCorpus
from sage.bootstrap.container import build_container
from sage.infrastructure.corpus import DirectoryCorpusReader


class Command(BaseCommand):
    help = "Parse every file under the knowledge-base directory into documents and passages."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--kb-dir", type=Path, default=None, help="Directory to ingest.")
        parser.add_argument("--force", action="store_true", help="Re-parse unchanged files too.")

    def handle(self, *args: Any, **options: Any) -> None:
        kb_dir: Path = options["kb_dir"] or settings.SAGE_KB_DIR
        if not kb_dir.is_dir():
            raise CommandError(f"Knowledge-base directory not found: {kb_dir}")
        container = build_container(settings.SAGE_CONFIG_PATH)
        if container.parser is None or container.documents is None:
            raise CommandError("The parser and document repository are not configured.")
        report = IngestCorpus(
            DirectoryCorpusReader(kb_dir), container.parser, container.documents, container.clock
        ).run(force=options["force"])

        self.stdout.write(f"corpus_hash: {report.corpus_hash}")
        for name, value in report.counts.items():
            self.stdout.write(f"{name}: {value}")
        for doc_id, message in report.warnings:
            self.stdout.write(self.style.WARNING(f"warning {doc_id}: {message}"))
        for doc_id, message in report.failed:
            self.stdout.write(self.style.ERROR(f"failed {doc_id}: {message}"))
        if report.failed:
            raise CommandError(f"{len(report.failed)} document(s) failed to parse")
