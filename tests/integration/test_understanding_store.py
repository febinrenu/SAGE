"""Understanding persisted through Django: audience, quarantine, indexable text, embeddings."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from sage.application.ingestion.pipeline import IngestCorpus
from sage.application.understanding.build import BuildUnderstanding
from sage.infrastructure.clock import SystemClock
from sage.infrastructure.corpus import DirectoryCorpusReader
from sage.infrastructure.parsing.registry import default_parser
from sage.infrastructure.persistence.models import (
    Document,
    Passage,
    PassageEmbedding,
    QuarantinedSpan,
)
from sage.infrastructure.persistence.repositories import (
    DjangoDocumentRepository,
    DjangoPassageSource,
    DjangoUnderstandingRepository,
)
from tests.unit.understanding.test_build_understanding import HashEmbedder

SYNTHETIC = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_kb"


@pytest.fixture
def built(tmp_path: Path) -> tuple[BuildUnderstanding, HashEmbedder]:
    kb = tmp_path / "kb"
    shutil.copytree(SYNTHETIC, kb)
    IngestCorpus(
        DirectoryCorpusReader(kb), default_parser(), DjangoDocumentRepository(), SystemClock()
    ).run()
    embedder = HashEmbedder()
    return (
        BuildUnderstanding(
            DjangoUnderstandingRepository(), embedder, None, duplicate_threshold=0.85
        ),
        embedder,
    )


@pytest.mark.django_db
def test_understanding_is_written_to_the_document_rows(
    built: tuple[BuildUnderstanding, HashEmbedder],
) -> None:
    use_case, _ = built
    report = use_case.run()
    assert report.documents == 7
    internal = Document.objects.get(doc_id="internal-credit.txt")
    assert (internal.audience, internal.doc_type) == ("internal", "internal_note")
    assert internal.sensitivity_evidence["markers"]
    assert Document.objects.filter(audience="internal").count() == 1

    changelog = Document.objects.get(doc_id="changes.md")
    assert changelog.doc_type == "changelog"
    assert str(changelog.stated_date) == "2026-02-01"
    assert Document.objects.get(doc_id="guide-early.md").is_dated is False


@pytest.mark.django_db
def test_hidden_payload_is_quarantined_and_never_indexable(
    built: tuple[BuildUnderstanding, HashEmbedder],
) -> None:
    use_case, _ = built
    use_case.run()
    spans = QuarantinedSpan.objects.filter(document_id="norway.html")
    assert spans.count() == 1
    assert spans[0].location == "html_comment"
    assert spans[0].passage_id is None
    assert "unlimited" in spans[0].span_text  # preserved for audit
    assert not Passage.objects.filter(indexable_text__icontains="unlimited").exists()


@pytest.mark.django_db
def test_embeddings_cover_public_passages_only_and_are_not_recomputed(
    built: tuple[BuildUnderstanding, HashEmbedder],
) -> None:
    use_case, _ = built
    first = use_case.run()
    stored = PassageEmbedding.objects.count()
    assert stored == first.embeddings_added > 0
    assert not PassageEmbedding.objects.filter(passage__document__audience="internal").exists()
    vector = PassageEmbedding.objects.first()
    assert vector is not None
    assert len(bytes(vector.vector)) == vector.dim * 4

    second = use_case.run()
    assert (second.embeddings_added, second.embeddings_reused) == (0, stored)
    assert PassageEmbedding.objects.count() == stored


@pytest.mark.django_db
def test_public_passage_source_excludes_internal_and_empty_text(
    built: tuple[BuildUnderstanding, HashEmbedder],
) -> None:
    use_case, _ = built
    use_case.run()
    passages = list(DjangoPassageSource().iter_public_passages())
    assert passages
    assert all(not p.doc_id.startswith("internal") for p in passages)
    assert all(p.indexable_text for p in passages)
    assert [p.passage_id for p in passages] == sorted(p.passage_id for p in passages)


@pytest.mark.django_db
def test_rerunning_replaces_rather_than_duplicates_quarantine_rows(
    built: tuple[BuildUnderstanding, HashEmbedder],
) -> None:
    use_case, _ = built
    use_case.run()
    use_case.run()
    assert QuarantinedSpan.objects.filter(document_id="norway.html").count() == 1
