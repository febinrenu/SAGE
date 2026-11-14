"""Ingestion into the database: an invented synthetic corpus and the real knowledge base."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from sage.application.ingestion.pipeline import IngestCorpus
from sage.application.ingestion.report import IngestionReport
from sage.infrastructure.clock import SystemClock
from sage.infrastructure.corpus import DirectoryCorpusReader
from sage.infrastructure.parsing.registry import default_parser
from sage.infrastructure.persistence.models import Document, IngestionRun, Passage
from sage.infrastructure.persistence.repositories import DjangoDocumentRepository

SYNTHETIC = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_kb"


def ingest(root: Path, *, force: bool = False) -> IngestionReport:
    use_case = IngestCorpus(
        DirectoryCorpusReader(root), default_parser(), DjangoDocumentRepository(), SystemClock()
    )
    return use_case.run(force=force)


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    target = tmp_path / "kb"
    shutil.copytree(SYNTHETIC, target)
    return target


@pytest.mark.django_db
def test_synthetic_corpus_is_stored_with_structure(corpus: Path) -> None:
    report = ingest(corpus)
    assert (report.total, report.created, report.failed) == (7, 7, ())
    assert Document.objects.count() == 7

    norway = Document.objects.get(doc_id="norway.html")
    assert norway.metadata["meta.last-modified"] == "2025-11-03"
    assert any(s["location"] == "html_comment" for s in norway.hidden_spans)
    assert "unlimited" not in norway.canonical_text
    assert not Passage.objects.filter(text__icontains="unlimited").exists()

    posts = Passage.objects.filter(document_id="forum-quota.txt", kind="forum_post")
    assert sorted(str(a) for a in posts.values_list("author", flat=True)) == ["kim", "sam"]

    entries = Passage.objects.filter(document_id="changes.md", kind="changelog_entry")
    assert [
        str(d) for d in entries.order_by("-entry_date").values_list("entry_date", flat=True)
    ] == [
        "2026-02-01",
        "2025-06-10",
    ]
    assert Passage.objects.filter(document_id="tiers.csv", kind="table_row").count() == 2


@pytest.mark.django_db
def test_reingesting_changes_nothing(corpus: Path) -> None:
    first = ingest(corpus)
    counts = (Document.objects.count(), Passage.objects.count())
    hashes = sorted(Passage.objects.values_list("passage_id", "content_hash"))
    second = ingest(corpus)
    assert (second.created, second.updated, second.unchanged) == (0, 0, 7)
    assert (Document.objects.count(), Passage.objects.count()) == counts
    assert sorted(Passage.objects.values_list("passage_id", "content_hash")) == hashes
    assert second.corpus_hash == first.corpus_hash
    assert IngestionRun.objects.count() == 2


@pytest.mark.django_db
def test_modifying_one_file_reparses_only_that_file(corpus: Path) -> None:
    ingest(corpus)
    untouched = Passage.objects.get(document_id="guide.md", ordinal=1).content_hash
    (corpus / "guide-early.md").write_text("# Early\n\n- Each team may hold 30 widgets.\n", "utf-8")
    report = ingest(corpus)
    assert (report.updated, report.unchanged) == (1, 6)
    assert Passage.objects.filter(document_id="guide-early.md", text__contains="30").exists()
    assert not Passage.objects.filter(document_id="guide-early.md", text__contains="25").exists()
    assert Passage.objects.get(document_id="guide.md", ordinal=1).content_hash == untouched


@pytest.mark.django_db
def test_removed_files_leave_the_store_with_their_passages(corpus: Path) -> None:
    ingest(corpus)
    (corpus / "tiers.csv").unlink()
    report = ingest(corpus)
    assert report.removed == 1
    assert not Document.objects.filter(doc_id="tiers.csv").exists()
    assert not Passage.objects.filter(document_id="tiers.csv").exists()


@pytest.mark.django_db
def test_a_broken_file_keeps_the_previous_version(corpus: Path) -> None:
    ingest(corpus)
    (corpus / "guide.md").write_bytes(b"\x00\x01\x02 now binary")
    report = ingest(corpus)
    assert [doc for doc, _ in report.failed] == ["guide.md"]
    assert Passage.objects.filter(document_id="guide.md", text__contains="40").exists()


@pytest.mark.django_db
def test_passages_are_unique_and_ordered_per_document(corpus: Path) -> None:
    ingest(corpus)
    for doc in Document.objects.all():
        ordinals = list(doc.passages.order_by("ordinal").values_list("ordinal", flat=True))
        assert ordinals == list(range(len(ordinals)))
        ids = list(doc.passages.values_list("passage_id", flat=True))
        assert all(i.startswith(f"{doc.doc_id}#p") for i in ids)


@pytest.mark.django_db
def test_real_knowledge_base_ingests_completely_and_idempotently(repo_root: Path) -> None:
    kb = repo_root / "data" / "kb"
    report = ingest(kb)
    assert report.total == 150
    assert report.failed == ()
    assert report.empty == 0
    assert Document.objects.count() == 150
    assert Passage.objects.filter(kind="forum_post").count() == 17
    assert Passage.objects.filter(kind="changelog_entry").count() == 20
    assert Passage.objects.count() > 700

    again = ingest(kb)
    assert (again.created, again.updated, again.unchanged) == (0, 0, 150)
    assert again.corpus_hash == report.corpus_hash


@pytest.mark.django_db
def test_real_knowledge_base_non_visible_html_never_enters_passages(repo_root: Path) -> None:
    ingest(repo_root / "data" / "kb")
    with_comments = [
        d
        for d in Document.objects.filter(format="html")
        if any(s["location"] == "html_comment" for s in d.hidden_spans)
    ]
    assert with_comments, "expected at least one page with a hidden comment"
    for doc in with_comments:
        comments = [s["text"] for s in doc.hidden_spans if s["location"] == "html_comment"]
        for passage in doc.passages.all():
            assert not any(comment in passage.text for comment in comments)
