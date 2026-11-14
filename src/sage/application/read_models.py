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


class PlatformCatalog(Protocol):
    """Configured model profiles and committed evaluation runs."""

    def list_models(self) -> Sequence[JsonObject]: ...

    def list_evaluations(self) -> list[JsonObject]: ...

    def get_evaluation(self, run_id: str) -> JsonObject | None: ...
