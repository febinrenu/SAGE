"""Composition root: the only place that wires adapters into use cases.

Each adapter is optional until the phase that provides it lands. Tests build their own
container with fakes; the web layer reads `answerer` and reports 503 while it is None.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sage.application.ports import (
    Clock,
    ContentCache,
    DocumentParser,
    DocumentRepository,
    Embedder,
    LLMProvider,
    PassageSource,
    QuestionAnswerer,
    ReadinessProbe,
    Retriever,
)
from sage.application.read_models import PlatformCatalog, ReadModels
from sage.bootstrap.config import SageConfig, load_config
from sage.infrastructure.clock import SystemClock
from sage.infrastructure.parsing.registry import default_parser


@dataclass
class Container:
    config: SageConfig
    clock: Clock
    parser: DocumentParser | None = None
    documents: DocumentRepository | None = None
    cache: ContentCache | None = None
    embedder: Embedder | None = None
    passage_source: PassageSource | None = None
    retriever: Retriever | None = None
    ingest_llm: LLMProvider | None = None
    answer_llm: LLMProvider | None = None
    readiness: ReadinessProbe | None = None
    answerer: QuestionAnswerer | None = None
    reader: ReadModels | None = None
    catalog: PlatformCatalog | None = None


_container: Container | None = None


def build_container(config_path: Path) -> Container:
    """Build the default container. Adapters are added here as their phases land."""
    # Adapters that need Django are imported here, after the app registry is ready.
    from sage.infrastructure.persistence.read_models import OrmReadModels
    from sage.infrastructure.persistence.repositories import DjangoDocumentRepository
    from sage.infrastructure.platform_catalog import FilePlatformCatalog

    root = config_path.resolve().parent.parent
    return Container(
        config=load_config(config_path),
        clock=SystemClock(),
        parser=default_parser(),
        documents=DjangoDocumentRepository(),
        reader=OrmReadModels(),
        catalog=FilePlatformCatalog(
            root / "config" / "providers.yaml", root / "evaluation" / "results"
        ),
    )


def set_container(container: Container | None) -> None:
    global _container
    _container = container


def get_container() -> Container | None:
    """The process-wide container, or None when none has been built yet."""
    return _container
