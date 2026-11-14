"""The outcome of one ingestion run."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IngestionReport:
    total: int
    created: int
    updated: int
    unchanged: int
    removed: int
    empty: int
    failed: tuple[tuple[str, str], ...]
    warnings: tuple[tuple[str, str], ...]
    corpus_hash: str

    @property
    def parsed(self) -> int:
        return self.created + self.updated

    @property
    def counts(self) -> dict[str, int]:
        return {
            "total": self.total,
            "created": self.created,
            "updated": self.updated,
            "unchanged": self.unchanged,
            "removed": self.removed,
            "empty": self.empty,
            "failed": len(self.failed),
        }
