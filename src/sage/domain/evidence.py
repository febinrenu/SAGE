"""The evidence graph: relations between claims, materialised fact states and evidence packs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from sage.domain.claims import Qualifiers, Value
from sage.domain.documents import Audience, DocType


class RelationType(StrEnum):
    SUPERSEDED_BY = "superseded_by"
    STALE_ASSERTION = "stale_assertion"
    CONFIRMED_BY = "confirmed_by"
    CONTRADICTS = "contradicts"
    CORROBORATES = "corroborates"
    DUPLICATE_OF = "duplicate_of"


class ResolutionStatus(StrEnum):
    RESOLVED_BY_CHANGELOG = "resolved_by_changelog"
    RESOLVED_BY_RECENCY_AND_SUPPORT = "resolved_by_recency_and_support"
    CONSENSUS = "consensus"
    SINGLE_SOURCE = "single_source"
    PER_ENTITY = "per_entity"
    UNRESOLVED = "unresolved"
    REMOVED = "removed"
    DEPRECATED = "deprecated"


@dataclass(frozen=True, slots=True)
class Relation:
    """A typed edge. `basis` is a machine-readable reason (event id, scores, margin)."""

    relation_type: RelationType
    src_claim_id: str
    dst_claim_id: str | None
    dst_event_id: str | None
    basis: str
    method: str


@dataclass(frozen=True, slots=True)
class FactState:
    """The resolved truth for one canonical key, with the explanation shown to users."""

    canonical_key: str
    subject: str
    attribute: str
    qualifiers: Qualifiers
    current_value: Value | None
    status: ResolutionStatus
    winning_claim_ids: tuple[str, ...]
    superseded_claim_ids: tuple[str, ...]
    conflicting_claim_ids: tuple[str, ...]
    basis_text: str
    confidence: float


@dataclass(frozen=True, slots=True)
class ConflictValue:
    value_text: str
    doc_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Conflict:
    """Documents that disagree on a fact, and how (or whether) the disagreement was resolved."""

    canonical_key: str
    doc_ids: tuple[str, ...]
    values: tuple[ConflictValue, ...]
    resolved: bool
    basis: str
    resolution: str


@dataclass(frozen=True, slots=True)
class PackedPassage:
    """A passage as it appears in an evidence pack: text plus source-quality context."""

    passage_id: str
    doc_id: str
    title: str
    doc_type: DocType
    audience: Audience
    date: date | None
    staleness: float
    reliability: float
    heading_path: tuple[str, ...]
    text: str
    claim_statuses: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class EvidencePack:
    """Everything the generator may see. Public passages only, by construction."""

    passages: tuple[PackedPassage, ...]
    fact_states: tuple[FactState, ...]
    conflicts: tuple[Conflict, ...]
