"""BuildUnderstanding: turn parsed documents into the source-quality layer (Checkpoint 1, part 1).

Per document: dates, audience, quarantined spans, document type, topic. Across documents:
near-duplicate clusters. Then embeddings for the public, indexable passages.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from sage.application.ports import Embedder, StructuredGenerator, UnderstandingRepository
from sage.application.understanding.dating import extract_date_info
from sage.application.understanding.doctype import classify_document, structural_features
from sage.application.understanding.duplicates import cluster_duplicates
from sage.application.understanding.injection import (
    indexable_texts,
    scan_document,
    verify_findings,
)
from sage.application.understanding.sensitivity import classify_audience
from sage.domain.documents import Audience, DocumentUnderstanding, ParsedDocument

_DOC_EMBED_CHARS = 1500


@dataclass(frozen=True, slots=True)
class UnderstandingReport:
    documents: int
    by_type: dict[str, int]
    dated: int
    undated: int
    internal: int
    quarantined_spans: int
    duplicate_clusters: int
    model_disagreements: int
    embeddings_added: int
    embeddings_reused: int
    notes: list[str] = field(default_factory=list)


class BuildUnderstanding:
    def __init__(
        self,
        repository: UnderstandingRepository,
        embedder: Embedder,
        generator: StructuredGenerator | None,
        *,
        duplicate_threshold: float,
    ) -> None:
        self._repository = repository
        self._embedder = embedder
        self._generator = generator
        self._duplicate_threshold = duplicate_threshold

    def run(self) -> UnderstandingReport:
        documents = sorted(self._repository.load_documents(), key=lambda d: d.doc_id)
        partial: dict[str, DocumentUnderstanding] = {}
        clean_text: dict[str, str] = {}

        for document in documents:
            partial[document.doc_id], clean_text[document.doc_id] = self._understand(document)

        clusters = self._clusters(documents, clean_text)
        results = [_with_cluster(partial[d.doc_id], clusters.get(d.doc_id)) for d in documents]
        self._repository.save_understanding(results)

        added, reused = self._embed_passages(documents, results)
        disagreements = sum(1 for r in results if r.doc_type_features.get("disagreement"))
        return UnderstandingReport(
            documents=len(results),
            by_type=dict(Counter(r.doc_type.value for r in results)),
            dated=sum(1 for r in results if r.date.is_dated),
            undated=sum(1 for r in results if not r.date.is_dated),
            internal=sum(1 for r in results if r.audience is Audience.INTERNAL),
            quarantined_spans=sum(len(r.findings) for r in results),
            duplicate_clusters=len({c for c in clusters.values() if c}),
            model_disagreements=disagreements,
            embeddings_added=added,
            embeddings_reused=reused,
        )

    def _understand(self, document: ParsedDocument) -> tuple[DocumentUnderstanding, str]:
        audience, evidence = classify_audience(document)
        findings = scan_document(document)
        if self._generator is not None and findings:
            findings = verify_findings(self._generator, findings)
        indexable = indexable_texts(document, findings)
        clean = "\n".join(t for t in indexable.values() if t)
        features = structural_features(document, internal_marker=audience is Audience.INTERNAL)
        doc_type, confidence, rationale, notes = classify_document(
            document, features, clean, self._generator
        )
        section = document.metadata.get("section")
        topic = f"{section}: {document.title}" if section else document.title
        return (
            DocumentUnderstanding(
                doc_id=document.doc_id,
                doc_type=doc_type,
                doc_type_confidence=confidence,
                doc_type_rationale=rationale,
                doc_type_features=notes,
                audience=audience,
                sensitivity_evidence=evidence,
                date=extract_date_info(document),
                topic_label=topic,
                duplicate_cluster_id=None,
                findings=findings,
                indexable_text=indexable,
            ),
            clean,
        )

    def _clusters(
        self, documents: list[ParsedDocument], clean_text: dict[str, str]
    ) -> dict[str, str | None]:
        if len(documents) < 2:
            return {d.doc_id: None for d in documents}
        ids = [d.doc_id for d in documents]
        texts = [f"{d.title}\n{clean_text[d.doc_id][:_DOC_EMBED_CHARS]}" for d in documents]
        vectors = self._embedder.embed(texts)
        titles = {d.doc_id: d.title for d in documents}
        return cluster_duplicates(ids, titles, vectors, self._duplicate_threshold)

    def _embed_passages(
        self, documents: list[ParsedDocument], results: list[DocumentUnderstanding]
    ) -> tuple[int, int]:
        public = {r.doc_id: r for r in results if r.audience is Audience.PUBLIC}
        existing = self._repository.embedded_passages()
        model = self._embedder.model_id
        pending: list[tuple[str, str, str]] = []  # (passage_id, content hash, text)
        reused = 0
        for document in documents:
            result = public.get(document.doc_id)
            if result is None:
                continue
            for passage in document.passages:
                text = result.indexable_text.get(passage.passage_id, "")
                if not text:
                    continue
                digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                if existing.get(passage.passage_id) == (model, digest):
                    reused += 1
                else:
                    pending.append((passage.passage_id, digest, text))
        if pending:
            vectors = self._embedder.embed([text for _, _, text in pending])
            self._repository.save_embeddings(
                [
                    (pid, model, digest, np.asarray(vector, dtype=np.float32))
                    for (pid, digest, _), vector in zip(pending, vectors, strict=True)
                ]
            )
        return len(pending), reused


def _with_cluster(result: DocumentUnderstanding, cluster_id: str | None) -> DocumentUnderstanding:
    return replace(result, duplicate_cluster_id=cluster_id)
