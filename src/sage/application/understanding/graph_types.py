"""Inputs and outputs of the evidence-graph stage."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sage.domain.changes import ChangeEvent
from sage.domain.claims import Claim
from sage.domain.documents import DocType
from sage.domain.evidence import Conflict, FactState, Relation
from sage.domain.reliability import ReliabilityStat


@dataclass(frozen=True, slots=True)
class DocInfo:
    doc_id: str
    title: str
    doc_type: DocType
    doc_date: date | None
    cluster: str | None


@dataclass(frozen=True, slots=True)
class GraphInputs:
    """Claims and events from public documents only, plus what is known about each document."""

    claims: tuple[Claim, ...]
    events: tuple[ChangeEvent, ...]
    docs: dict[str, DocInfo]


@dataclass(frozen=True, slots=True)
class DocUpdate:
    alpha: float
    beta: float
    staleness: float
    adjudicated: int
    inferred_upper_bound: date | None


@dataclass(frozen=True, slots=True)
class EvidenceGraph:
    relations: tuple[Relation, ...]
    fact_states: tuple[FactState, ...]
    conflicts: tuple[Conflict, ...]
    reliability: tuple[ReliabilityStat, ...]
    doc_updates: dict[str, DocUpdate]
    timeline_issues: tuple[str, ...] = ()
    corroboration: tuple[int, int] = (0, 0)  # (keys where the newest dated page agrees, keys)
    notes: list[str] = field(default_factory=list)
