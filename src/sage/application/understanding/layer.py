"""Data carried between the claim stages and the store."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from sage.domain.changes import ChangeEvent, EntityAlias, UnparsedEntry
from sage.domain.claims import Claim, EnumerationClaim
from sage.domain.documents import DocType, ParsedDocument


@dataclass(frozen=True, slots=True)
class ExtractionInput:
    """One public document with its cleaned (quarantine-free) passage text."""

    document: ParsedDocument
    texts: Mapping[str, str]
    doc_type: DocType
    doc_date: date | None


@dataclass(frozen=True, slots=True)
class CanonicalGroup:
    group_id: str
    subject: str
    attribute: str


@dataclass(frozen=True, slots=True)
class ClaimLayer:
    """The complete, verified claim layer. Replaces whatever was stored before."""

    claims: tuple[Claim, ...]
    events: tuple[ChangeEvent, ...]
    unparsed: tuple[UnparsedEntry, ...]
    enumerations: tuple[EnumerationClaim, ...]
    aliases: tuple[EntityAlias, ...]
    entities: tuple[tuple[str, str], ...]  # (kind, canonical name)
    groups: Mapping[str, CanonicalGroup] = field(default_factory=dict)  # canonical_key -> group
