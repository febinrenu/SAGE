"""Composition root: the only place that wires adapters into use cases.

Each adapter is optional until the phase that provides it lands. Tests build their own
container with fakes; the web layer reads `answerer` and reports 503 while it is None.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from sage.application.ports import (
    AskTraceSink,
    ClaimLayerRepository,
    Clock,
    ContentCache,
    DocumentParser,
    DocumentRepository,
    Embedder,
    EvidenceGraphRepository,
    LLMProvider,
    PassageSource,
    QuestionAnswerer,
    ReadinessProbe,
    Retriever,
    UnderstandingRepository,
)
from sage.application.read_models import EvidenceInsights, PlatformCatalog, ReadModels
from sage.bootstrap.config import SageConfig, load_config
from sage.infrastructure.clock import SystemClock
from sage.infrastructure.parsing.registry import default_parser

if TYPE_CHECKING:
    from sage.application.answering.orchestrator import AnswerQuestion


@dataclass
class Container:
    config: SageConfig
    clock: Clock
    parser: DocumentParser | None = None
    documents: DocumentRepository | None = None
    understanding: UnderstandingRepository | None = None
    claim_layer: ClaimLayerRepository | None = None
    graph: EvidenceGraphRepository | None = None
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
    traces: AskTraceSink | None = None
    insights: EvidenceInsights | None = None


_container: Container | None = None


def build_container(config_path: Path) -> Container:
    """Build the default container. Adapters are added here as their phases land."""
    # Adapters that need Django are imported here, after the app registry is ready.
    from sage.application.answering.insights import KnowledgeInsights
    from sage.bootstrap.retrieval import build_retrieval
    from sage.infrastructure.cache.content_cache import FileContentCache
    from sage.infrastructure.embeddings.cached import CachedEmbedder
    from sage.infrastructure.embeddings.fastembed_embedder import FastembedEmbedder
    from sage.infrastructure.persistence.contextual_source import DjangoContextualPassageSource
    from sage.infrastructure.persistence.read_models import OrmReadModels
    from sage.infrastructure.persistence.repositories import (
        DjangoAskTraceSink,
        DjangoClaimLayerRepository,
        DjangoDocumentRepository,
        DjangoEvidenceGraphRepository,
        DjangoPassageSource,
        DjangoUnderstandingRepository,
    )
    from sage.infrastructure.platform_catalog import FilePlatformCatalog

    root = config_path.resolve().parent.parent
    config = load_config(config_path)
    cache = FileContentCache(root / "data" / "derived" / "cache")
    inner_embedder = FastembedEmbedder()
    embedder = CachedEmbedder(inner_embedder, cache)
    retrieval = build_retrieval(
        DjangoContextualPassageSource(),
        embedder,
        candidate_k=config.retrieval.candidate_k,
        rrf_k=config.retrieval.rrf_k,
    )
    container = Container(
        config=config,
        clock=SystemClock(),
        embedder=embedder,
        retriever=retrieval,
        readiness=retrieval,
        parser=default_parser(),
        documents=DjangoDocumentRepository(),
        understanding=DjangoUnderstandingRepository(),
        claim_layer=DjangoClaimLayerRepository(),
        graph=DjangoEvidenceGraphRepository(),
        passage_source=DjangoPassageSource(),
        cache=cache,
        reader=OrmReadModels(),
        catalog=FilePlatformCatalog(
            root / "config" / "providers.yaml",
            root / "evaluation" / "results",
            root / "data" / "overrides.yaml",
        ),
    )
    answerer = _build_answerer(container, inner_embedder.common_words)
    container.answerer = answerer
    container.traces = DjangoAskTraceSink()
    container.insights = KnowledgeInsights(answerer.knowledge, answerer.trial)
    return container


def _build_answerer(
    container: Container, common_words: Callable[[], frozenset[str]]
) -> AnswerQuestion:
    """The question-answering use case, with knowledge and the model loaded lazily."""
    from sage.application.answering.knowledge import Knowledge, build_knowledge
    from sage.application.answering.orchestrator import AnswerQuestion
    from sage.domain.errors import NotReadyError, ProviderError
    from sage.infrastructure.llm.extractive import EXTRACTIVE_MODEL
    from sage.infrastructure.llm.registry import (
        ConfigError,
        build_profile,
        load_config,
        selected_profile,
    )
    from sage.infrastructure.llm.structured_generator import ProviderStructuredGenerator
    from sage.infrastructure.persistence.repositories import (
        DjangoConversationStore,
        DjangoKnowledgeRepository,
    )

    config = container.config
    graph, retriever = container.graph, container.retriever
    if graph is None or retriever is None:
        raise RuntimeError("The graph repository and retriever are required to answer questions.")

    def load() -> Knowledge:
        try:
            inputs = graph.load_graph_inputs()
            data = DjangoKnowledgeRepository().load_knowledge_data()
        except Exception as exc:  # any storage failure means "not ready", never a 500
            raise NotReadyError(("the evidence store could not be read",)) from exc
        if not data.passages or not inputs.claims:
            raise NotReadyError(("no evidence loaded; run ingestion, claims and graph first",))
        data = replace(data, common_words=common_words())
        return build_knowledge(
            inputs,
            data,
            tau_margin=config.resolution.tau_margin,
            half_life_days=config.resolution.recency_half_life_days,
        )

    built: dict[str, ProviderStructuredGenerator | None] = {}

    def generator_for(profile: str | None) -> ProviderStructuredGenerator | None:
        """The generator for a profile, built once. Extractive or misconfigured means none."""
        key = profile or ""
        if key not in built:
            try:
                provider = build_profile(profile)
                built[key] = (
                    ProviderStructuredGenerator(provider)
                    if provider.model != EXTRACTIVE_MODEL
                    else None
                )
            except (ConfigError, ProviderError, ValueError):
                built[key] = None  # the extractive composer answers rather than fail to start
        return built[key]

    try:
        profiles = tuple(sorted(p for p in load_config()["profiles"] if p != "test"))
    except (ConfigError, OSError):
        profiles = ()
    from django.conf import settings

    return AnswerQuestion(
        knowledge=load,
        retriever=retriever,
        generator=generator_for(selected_profile("answer")),
        candidate_k=config.retrieval.candidate_k,
        pack_max_passages=config.retrieval.pack_max_passages,
        conversations=DjangoConversationStore(),
        generator_for=generator_for,
        profiles=profiles,
        allow_profile_override=bool(getattr(settings, "SAGE_ALLOW_PROFILE_OVERRIDE", False)),
    )


def set_container(container: Container | None) -> None:
    global _container
    _container = container


def get_container() -> Container | None:
    """The process-wide container, or None when none has been built yet."""
    return _container


PROMPT_VERSION = "understanding-v1"


def build_understanding(container: Container, *, profile: str | None, use_llm: bool):  # type: ignore[no-untyped-def]
    """Wire the BuildUnderstanding use case with a cached embedder and an optional model."""
    from sage.application.understanding.build import BuildUnderstanding
    from sage.application.understanding.llm_cache import CachedStructuredGenerator
    from sage.infrastructure.embeddings.cached import CachedEmbedder
    from sage.infrastructure.embeddings.fastembed_embedder import FastembedEmbedder
    from sage.infrastructure.llm.extractive import EXTRACTIVE_MODEL
    from sage.infrastructure.llm.registry import build_profile, selected_profile
    from sage.infrastructure.llm.structured_generator import ProviderStructuredGenerator

    if container.understanding is None or container.cache is None:
        raise RuntimeError("The understanding repository and cache are not configured.")
    embedder = CachedEmbedder(FastembedEmbedder(), container.cache)
    generator: CachedStructuredGenerator | None = None
    if use_llm:
        provider = build_profile(profile or selected_profile("ingest"))
        if provider.model != EXTRACTIVE_MODEL:
            generator = CachedStructuredGenerator(
                ProviderStructuredGenerator(provider), container.cache, PROMPT_VERSION
            )
    use_case = BuildUnderstanding(
        container.understanding,
        embedder,
        generator,
        duplicate_threshold=container.config.understanding.duplicate_similarity_threshold,
    )
    return use_case, generator


def build_claims(container: Container, *, profile: str | None):  # type: ignore[no-untyped-def]
    """Wire BuildClaims. Extraction needs a real model, so the extractive profile is refused."""
    from sage.application.understanding.build_claims import BuildClaims
    from sage.application.understanding.llm_cache import CachedStructuredGenerator
    from sage.infrastructure.embeddings.cached import CachedEmbedder
    from sage.infrastructure.embeddings.fastembed_embedder import FastembedEmbedder
    from sage.infrastructure.llm.extractive import EXTRACTIVE_MODEL
    from sage.infrastructure.llm.registry import build_profile, selected_profile
    from sage.infrastructure.llm.structured_generator import ProviderStructuredGenerator

    if container.claim_layer is None or container.cache is None:
        raise RuntimeError("The claim repository and cache are not configured.")
    provider = build_profile(profile or selected_profile("ingest"))
    if provider.model == EXTRACTIVE_MODEL:
        raise RuntimeError(
            "Claim extraction needs a language model. Set SAGE_INGEST_LLM_PROFILE or pass "
            "--profile (for example groq), or load the committed snapshot instead."
        )
    generator = CachedStructuredGenerator(
        ProviderStructuredGenerator(provider), container.cache, PROMPT_VERSION
    )
    embedder = CachedEmbedder(FastembedEmbedder(), container.cache)
    use_case = BuildClaims(
        container.claim_layer,
        embedder,
        generator,
        group_threshold=container.config.understanding.canonical_group_similarity_threshold,
    )
    return use_case, generator


def build_evidence_graph(container: Container):  # type: ignore[no-untyped-def]
    """Wire BuildEvidenceGraph with the tuned resolution thresholds."""
    from sage.application.understanding.build_graph import BuildEvidenceGraph

    if container.graph is None:
        raise RuntimeError("The evidence graph repository is not configured.")
    return BuildEvidenceGraph(
        container.graph,
        tau_margin=container.config.resolution.tau_margin,
        half_life_days=container.config.resolution.recency_half_life_days,
    )
