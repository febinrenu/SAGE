"""Documents, passages and the source-quality labels attached to them."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum


class DocType(StrEnum):
    """Structural label of a document. A label, never a trust level."""

    REFERENCE_ARTICLE = "reference_article"
    CHANGELOG = "changelog"
    ANNOUNCEMENT = "announcement"
    FORUM_THREAD = "forum_thread"
    INTERNAL_NOTE = "internal_note"
    DATA_TABLE = "data_table"
    MARKETING_PAGE = "marketing_page"
    REGIONAL_PAGE = "regional_page"
    EXPORTED_DOCUMENT = "exported_document"
    OTHER = "other"


class Audience(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"


class DateSource(StrEnum):
    """Where a document date came from. `NONE` means the document is undated."""

    LABELLED_LAST_UPDATED = "labelled_last_updated"
    HTML_META = "html_meta"
    TITLE_SUFFIX = "title_suffix"
    ENTRY_DATES = "entry_dates"
    POST_DATES = "post_dates"
    INFERRED_FROM_TIMELINE = "inferred_from_timeline"
    NONE = "none"


class PassageKind(StrEnum):
    TITLE = "title"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    CHANGELOG_ENTRY = "changelog_entry"
    FORUM_POST = "forum_post"
    TABLE_ROW = "table_row"


class HiddenLocation(StrEnum):
    """Where non-visible text was found. Never indexed as normal text."""

    HTML_COMMENT = "html_comment"
    HTML_SCRIPT = "html_script"
    HTML_HIDDEN_ELEMENT = "html_hidden_element"
    HTML_META = "html_meta"


@dataclass(frozen=True, slots=True)
class DateInfo:
    """Dates found for a document. Never invented: `stated_date` is None when absent."""

    stated_date: date | None = None
    source: DateSource = DateSource.NONE
    confidence: float = 0.0
    effective_dates: tuple[date, ...] = ()
    inferred_upper_bound: date | None = None

    @property
    def is_dated(self) -> bool:
        return self.stated_date is not None


@dataclass(frozen=True, slots=True)
class Passage:
    """The unit of citation: one bullet, paragraph, changelog entry, forum post or table row."""

    passage_id: str
    doc_id: str
    ordinal: int
    kind: PassageKind
    heading_path: tuple[str, ...]
    text: str
    indexable_text: str
    char_start: int
    char_end: int
    content_hash: str
    author: str | None = None
    posted_at: date | None = None
    entry_date: date | None = None


@dataclass(frozen=True, slots=True)
class HiddenSpan:
    """Text that is not visible to a reader, captured so the injection scanner can judge it."""

    location: HiddenLocation
    text: str


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    """Parser output: canonical text, passages and structural metadata."""

    doc_id: str
    title: str
    format: str
    canonical_text: str
    passages: tuple[Passage, ...]
    content_hash: str
    raw_text: str = ""
    hidden_spans: tuple[HiddenSpan, ...] = ()
    metadata: Mapping[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()

    @property
    def is_empty(self) -> bool:
        return not self.canonical_text.strip()


@dataclass(frozen=True, slots=True)
class DocumentProfile:
    """The source-quality layer entry for one document (Checkpoint 1)."""

    doc_id: str
    title: str
    doc_type: DocType
    doc_type_confidence: float
    doc_type_rationale: str
    audience: Audience
    date: DateInfo
    topic_label: str
    duplicate_cluster_id: str | None
    reliability_alpha: float
    reliability_beta: float
    staleness: float


@dataclass(frozen=True, slots=True)
class QuarantineFinding:
    """A span judged to be an instruction aimed at an AI or an unsafe request.

    `passage_id` is None for non-visible spans (comments, scripts, hidden elements).
    """

    doc_id: str
    passage_id: str | None
    span_text: str
    location: str
    detector: str
    score: float
    reason: str


@dataclass(frozen=True, slots=True)
class DocumentUnderstanding:
    """Everything Checkpoint 1 learns about one document before claims are extracted."""

    doc_id: str
    doc_type: DocType
    doc_type_confidence: float
    doc_type_rationale: str
    doc_type_features: Mapping[str, object]
    audience: Audience
    sensitivity_evidence: tuple[str, ...]
    date: DateInfo
    topic_label: str
    duplicate_cluster_id: str | None
    findings: tuple[QuarantineFinding, ...]
    indexable_text: Mapping[str, str]
