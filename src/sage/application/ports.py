"""Ports: the interfaces the application core depends on. Adapters live in `infrastructure`.

Frozen at `contracts-v1`. Device B implements the LLM, embedding, index and retrieval ports;
Device A owns the parser, repository and use-case ports.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel

from sage.application.ingestion.report import IngestionReport
from sage.application.understanding.graph_types import EvidenceGraph, GraphInputs
from sage.application.understanding.layer import ClaimLayer, ExtractionInput
from sage.domain.answers import AskResult
from sage.domain.documents import DocumentUnderstanding, ParsedDocument

# --------------------------------------------------------------------------- time and cache


class Clock(Protocol):
    def now(self) -> datetime: ...


class ContentCache(Protocol):
    """Content-addressed cache for ingest-time work. Keyed by (namespace, input hash)."""

    def get(self, namespace: str, key: str) -> str | None: ...

    def put(self, namespace: str, key: str, value: str) -> None: ...


# --------------------------------------------------------------------------- LLM providers


@dataclass(frozen=True, slots=True)
class Message:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class Capabilities:
    json_schema: bool
    seed: bool
    max_context: int


@dataclass(frozen=True, slots=True)
class LLMRequest:
    """`stage` names the pipeline stage; it feeds cache keys and instrumentation."""

    messages: tuple[Message, ...]
    stage: str
    json_schema: Mapping[str, Any] | None = None
    temperature: float = 0.0
    max_tokens: int = 1024
    seed: int | None = 0
    timeout_s: float = 30.0


@dataclass(frozen=True, slots=True)
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass(frozen=True, slots=True)
class LLMResponse:
    text: str
    parsed: Mapping[str, Any] | None
    usage: Usage
    latency_ms: int
    finish_reason: str
    provider: str
    model: str
    attempts: int = 1
    fell_back_from: str | None = None


class LLMProvider(Protocol):
    """Raises only `sage.domain.errors.ProviderError` subclasses."""

    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str: ...

    @property
    def capabilities(self) -> Capabilities: ...

    def generate(self, request: LLMRequest) -> LLMResponse: ...


class StructuredGenerator(Protocol):
    """Schema-validated generation (with one repair attempt). Raises `ProviderError` on failure."""

    @property
    def model_id(self) -> str: ...

    def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M: ...


# --------------------------------------------------------------------------- parsing


class DocumentParser(Protocol):
    """Format-specific parser. `supports` sniffs bytes; the extension is only a hint."""

    def supports(self, doc_id: str, raw: bytes) -> bool: ...

    def parse(self, doc_id: str, raw: bytes) -> ParsedDocument: ...


# --------------------------------------------------------------------------- retrieval


@dataclass(frozen=True, slots=True)
class IndexedText:
    item_id: str
    text: str


@dataclass(frozen=True, slots=True)
class ScoredId:
    item_id: str
    score: float


class Embedder(Protocol):
    @property
    def model_id(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
        """Return an (n, dimension) float32 matrix of L2-normalised vectors."""
        ...


class LexicalIndex(Protocol):
    def build(self, items: Sequence[IndexedText]) -> None: ...

    def search(self, query: str, k: int) -> list[ScoredId]:
        """Best first; ties broken by `item_id` ascending so ordering is deterministic."""
        ...


class VectorIndex(Protocol):
    def build(self, item_ids: Sequence[str], vectors: NDArray[np.float32]) -> None: ...

    def search(self, vector: NDArray[np.float32], k: int) -> list[ScoredId]:
        """Cosine similarity, best first; ties broken by `item_id` ascending."""
        ...


class Retriever(Protocol):
    """Hybrid candidate generation over PUBLIC passages only (BM25 + dense, fused)."""

    def retrieve(self, query: str, expansion_terms: Sequence[str], k: int) -> list[ScoredId]: ...


@dataclass(frozen=True, slots=True)
class PublicPassage:
    passage_id: str
    doc_id: str
    indexable_text: str


class PassageSource(Protocol):
    """Supplies passages for index building. Internal and quarantined text never appear."""

    def iter_public_passages(self) -> Iterable[PublicPassage]: ...


# --------------------------------------------------------------------------- persistence


@dataclass(frozen=True, slots=True)
class RawFile:
    """One source file: a stable id (KB-relative path) and its exact bytes."""

    doc_id: str
    content: bytes


class CorpusReader(Protocol):
    def read_all(self) -> Iterable[RawFile]: ...


class DocumentRepository(Protocol):
    def content_hash(self, doc_id: str) -> str | None:
        """SHA-256 of the stored source bytes, or None when the document is unknown."""
        ...

    def save_parsed(self, document: ParsedDocument) -> None:
        """Insert or replace one document and all of its passages atomically."""
        ...

    def doc_ids(self) -> list[str]: ...

    def delete_documents(self, doc_ids: Sequence[str]) -> None: ...

    def record_run(
        self, report: IngestionReport, started_at: datetime, finished_at: datetime
    ) -> None: ...


# --------------------------------------------------------------------------- use cases


@dataclass(frozen=True, slots=True)
class AskRequest:
    question: str
    request_id: str
    conversation_id: str | None = None
    include_trace: bool = False
    profile: str | None = None


class AskTraceSink(Protocol):
    """Records how a request was answered (timings, outcome, model). Must never raise."""

    def record(self, request: AskRequest, result: AskResult) -> None: ...


@runtime_checkable
class QuestionAnswerer(Protocol):
    """The single entry point behind POST /ask. Raises `NotReadyError` when the KB is not loaded."""

    def ask(self, request: AskRequest) -> AskResult: ...


class ReadinessProbe(Protocol):
    def reasons_not_ready(self) -> tuple[str, ...]:
        """Empty tuple means ready."""
        ...


class UnderstandingRepository(Protocol):
    """Reads parsed documents and stores the understanding layer. Owned by the core."""

    def load_documents(self) -> list[ParsedDocument]: ...

    def save_understanding(self, results: Sequence[DocumentUnderstanding]) -> None:
        """Replace all understanding for these documents, including quarantined spans."""
        ...

    def embedded_passages(self) -> dict[str, tuple[str, str]]:
        """passage_id -> (model_id, content_hash) for stored passage embeddings."""
        ...

    def save_embeddings(
        self,
        items: Sequence[tuple[str, str, str, NDArray[np.float32]]],
    ) -> None:
        """Store (passage_id, model_id, content_hash, vector) rows."""
        ...


class ClaimLayerRepository(Protocol):
    """Loads cleaned public documents for extraction and stores the verified claim layer."""

    def load_extraction_inputs(self) -> list[ExtractionInput]: ...

    def save_claim_layer(self, layer: ClaimLayer) -> None:
        """Replace the whole claim layer (and everything derived from it) atomically."""
        ...


class EvidenceGraphRepository(Protocol):
    """Loads public claims and events and stores relations, fact states and reliability."""

    def load_graph_inputs(self) -> GraphInputs: ...

    def save_graph(self, graph: EvidenceGraph) -> None:
        """Replace relations, fact states and reliability statistics atomically."""
        ...
