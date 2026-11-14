"""Structured facts (claims) extracted from passages, with typed normalised values."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum


class ValueKind(StrEnum):
    NUMBER = "number"
    MONEY = "money"
    PERCENT = "percent"
    DURATION = "duration"
    RANGE = "range"
    BOOLEAN = "boolean"
    ENUM = "enum"
    TEXT = "text"


class Polarity(StrEnum):
    AFFIRMED = "affirmed"
    NEGATED = "negated"


class ExtractionMethod(StrEnum):
    PATTERN = "pattern"
    LLM = "llm"
    PATTERN_AND_LLM = "pattern_and_llm"


@dataclass(frozen=True, slots=True)
class Value:
    """A normalised value. Two values are compared on `kind`, `unit`, `currency` and numbers."""

    kind: ValueKind
    text: str
    number: Decimal | None = None
    low: Decimal | None = None
    high: Decimal | None = None
    unit: str | None = None
    currency: str | None = None
    boolean: bool | None = None


# A qualifier set is stored sorted and hashable: ((dimension, value), ...).
Qualifiers = tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class Claim:
    """One verified statement of fact tied to the passage that states it."""

    claim_id: str
    passage_id: str
    doc_id: str
    subject: str
    attribute: str
    qualifiers: Qualifiers
    value_text: str
    value: Value
    polarity: Polarity
    asserted_at: date | None
    extraction_method: ExtractionMethod
    extraction_confidence: float
    canonical_key: str | None = None
    group_id: str | None = None


@dataclass(frozen=True, slots=True)
class EnumerationClaim:
    """A passage that states a complete set. Powers closed-world grounding of entities."""

    passage_id: str
    entity_kind: str
    members: tuple[str, ...]
    closed: bool
