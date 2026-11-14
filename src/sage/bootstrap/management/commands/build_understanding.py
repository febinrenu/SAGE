"""Build the source-quality layer: dates, types, audience, quarantined spans, duplicates."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from sage.bootstrap.container import build_container, build_understanding


class Command(BaseCommand):
    help = "Label every ingested document and quarantine injected spans (idempotent)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--profile", default=None, help="LLM profile for ingest-time calls.")
        parser.add_argument("--no-llm", action="store_true", help="Use structure only.")

    def handle(self, *args: Any, **options: Any) -> None:
        container = build_container(settings.SAGE_CONFIG_PATH)
        use_case, generator = build_understanding(
            container, profile=options["profile"], use_llm=not options["no_llm"]
        )
        report = use_case.run()
        self.stdout.write(f"documents: {report.documents}")
        self.stdout.write(f"by_type: {report.by_type}")
        self.stdout.write(f"dated: {report.dated}  undated: {report.undated}")
        self.stdout.write(f"internal: {report.internal}")
        self.stdout.write(f"quarantined_spans: {report.quarantined_spans}")
        self.stdout.write(f"duplicate_clusters: {report.duplicate_clusters}")
        self.stdout.write(f"model_disagreements: {report.model_disagreements}")
        self.stdout.write(
            f"embeddings: added={report.embeddings_added} reused={report.embeddings_reused}"
        )
        if generator is not None:
            self.stdout.write(f"model_calls: made={generator.misses} cached={generator.hits}")
