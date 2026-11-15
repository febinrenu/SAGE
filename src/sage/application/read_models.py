"""Read-only query ports behind the inspection endpoints.

Everything returned is public data already shaped for JSON. Internal documents and
quarantined text never cross this boundary: adapters filter at the source.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol

JsonObject = dict[str, Any]


class ReadModels(Protocol):
    """Source-quality layer: documents, facts, conflicts and conversations."""

    def list_documents(
        self,
        *,
        doc_type: str | None = None,
        dated: bool | None = None,
        stale: bool | None = None,
        q: str | None = None,
    ) -> list[JsonObject]: ...

    def get_document(self, doc_id: str) -> JsonObject | None:
        """Metadata and passages. Quarantined spans appear only as redacted markers."""
        ...

    def list_facts(
        self, *, key: str | None = None, status: str | None = None
    ) -> list[JsonObject]: ...

    def get_fact(self, canonical_key: str) -> JsonObject | None: ...

    def list_conflicts(self, *, status: str | None = None) -> list[JsonObject]: ...

    def get_conversation(self, conversation_id: str) -> JsonObject | None: ...

    def corpus_overview(self) -> JsonObject:
        """Counts over public documents; restricted documents appear only as a count."""
        ...

    def source_quality(self) -> JsonObject: ...

    def unparsed_entries(self) -> list[JsonObject]: ...

    def activity(self, days: int) -> JsonObject:
        """Aggregates over request traces. Never question text or request ids."""
        ...

    def model_outcomes(self, limit: int = 500) -> JsonObject: ...


class PlatformCatalog(Protocol):
    """Configured model profiles and committed evaluation runs."""

    def list_models(self) -> Sequence[JsonObject]: ...

    def list_evaluations(self) -> list[JsonObject]: ...

    def get_evaluation(self, run_id: str) -> JsonObject | None: ...

    def evaluation_responses(
        self,
        run_id: str,
        *,
        item_id: str | None = None,
        status: str | None = None,
        level: str | None = None,
        split: str | None = None,
        failed: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> JsonObject | None: ...

    def evaluation_report(self, run_id: str) -> JsonObject | None: ...

    def evaluation_extra(self, run_id: str, name: str) -> JsonObject | None: ...

    def overrides(self) -> list[JsonObject]: ...

    def model_status(self, *, per_request_selection: bool) -> JsonObject: ...


class EvidenceInsights(Protocol):
    """The judgement behind the answers: conflicts, relations, the change timeline, reliability.

    Read from the same knowledge that answers questions. Raises `NotReadyError` before the
    knowledge base is loaded.
    """

    def summary(self) -> JsonObject: ...

    def conflicts(self, status: str | None = None) -> list[JsonObject]: ...

    def fact_trail(self, key: str) -> JsonObject | None: ...

    def changes(self) -> JsonObject: ...

    def reliability(self) -> JsonObject: ...

    def document_claims(self, doc_id: str) -> list[JsonObject]: ...

    def examples(self) -> list[JsonObject]: ...
