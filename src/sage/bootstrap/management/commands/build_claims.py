"""Extract verified claims and change events, then assign canonical keys."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from sage.bootstrap.container import build_claims, build_container


class Command(BaseCommand):
    help = "Build the verified claim layer from cleaned public documents (cached, resumable)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--profile", default=None, help="LLM profile for ingest-time calls.")

    def handle(self, *args: Any, **options: Any) -> None:
        container = build_container(settings.SAGE_CONFIG_PATH)
        try:
            use_case, generator = build_claims(container, profile=options["profile"])
        except RuntimeError as exc:
            raise CommandError(str(exc)) from exc
        report = use_case.run()
        self.stdout.write(f"documents: {report.documents}")
        self.stdout.write(f"claims: {report.claims}")
        self.stdout.write(f"rejected: {report.rejected}")
        self.stdout.write(f"events: {report.events}  unparsed_entries: {report.unparsed_entries}")
        self.stdout.write(f"aliases: {report.aliases}  enumerations: {report.enumerations}")
        self.stdout.write(
            f"canonical_keys: {report.keys}  multi_value_keys: {report.multi_value_keys}"
        )
        self.stdout.write(f"numeric_coverage: {report.numeric_coverage:.1%}")
        self.stdout.write(
            f"canonical_groups: model_confirmed={report.model_splits} "
            f"split_without_model={report.fallback_splits}"
        )
        self.stdout.write(f"model_calls: made={generator.misses} cached={generator.hits}")
        for failure in report.failed_documents:
            self.stdout.write(self.style.ERROR(f"failed {failure}"))
