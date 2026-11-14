"""Changelog interpretation: dated change events and entity aliases created by renames."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from sage.domain.claims import Qualifiers, Value


class ChangeKind(StrEnum):
    CHANGED = "changed"
    RENAMED = "renamed"
    DEPRECATED = "deprecated"
    REMOVED = "removed"
    LAUNCHED = "launched"
    ADDED_LIMIT = "added_limit"
    REMOVED_FEATURE = "removed_feature"


@dataclass(frozen=True, slots=True)
class ChangeEvent:
    """One effect of a dated changelog entry, verified against its passage."""

    event_id: str
    passage_id: str
    doc_id: str
    effective_date: date
    kind: ChangeKind
    subject: str
    attribute: str | None
    scope: Qualifiers
    old_value: Value | None
    new_value: Value | None
    old_value_text: str | None = None
    new_value_text: str | None = None
    sunset_date: date | None = None
    canonical_key: str | None = None
    group_id: str | None = None


@dataclass(frozen=True, slots=True)
class UnparsedEntry:
    """A changelog entry that produced no event. Recorded explicitly, never dropped silently."""

    passage_id: str
    entry_date: date | None
    reason: str


@dataclass(frozen=True, slots=True)
class EntityAlias:
    """`alias` named `entity` before `valid_from`. A rename is not a contradiction."""

    alias: str
    entity: str
    valid_from: date
    source_event_id: str
