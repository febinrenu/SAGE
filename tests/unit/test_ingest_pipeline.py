"""IngestCorpus behaviour with in-memory fakes: idempotency, incremental runs and failures."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime

from sage.application.ingestion.pipeline import IngestCorpus
from sage.application.ingestion.report import IngestionReport
from sage.application.ports import RawFile
from sage.domain.documents import ParsedDocument
from sage.infrastructure.parsing.registry import default_parser


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 11, 14, tzinfo=UTC)


class MemoryReader:
    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files

    def read_all(self) -> Iterable[RawFile]:
        return [RawFile(doc_id=k, content=v) for k, v in self.files.items()]


class MemoryRepository:
    def __init__(self) -> None:
        self.docs: dict[str, ParsedDocument] = {}
        self.saves: list[str] = []
        self.runs: list[IngestionReport] = []

    def content_hash(self, doc_id: str) -> str | None:
        doc = self.docs.get(doc_id)
        return doc.content_hash if doc else None

    def save_parsed(self, document: ParsedDocument) -> None:
        self.docs[document.doc_id] = document
        self.saves.append(document.doc_id)

    def doc_ids(self) -> list[str]:
        return sorted(self.docs)

    def delete_documents(self, doc_ids: Sequence[str]) -> None:
        for doc_id in doc_ids:
            self.docs.pop(doc_id, None)

    def record_run(
        self, report: IngestionReport, started_at: datetime, finished_at: datetime
    ) -> None:
        self.runs.append(report)


FILES = {
    "a.md": b"# A\n\n- one\n",
    "b.md": b"# B\n\n- two\n",
    "blank.md": b"   \n",
}


def make(files: dict[str, bytes]) -> tuple[IngestCorpus, MemoryReader, MemoryRepository]:
    reader, repo = MemoryReader(dict(files)), MemoryRepository()
    return IngestCorpus(reader, default_parser(), repo, FixedClock()), reader, repo


def test_first_run_creates_everything_and_counts_empty_files() -> None:
    use_case, _, repo = make(FILES)
    report = use_case.run()
    assert (report.total, report.created, report.unchanged, report.empty) == (3, 3, 0, 1)
    assert report.failed == ()
    assert sorted(repo.docs) == ["a.md", "b.md", "blank.md"]
    assert report.warnings == (("blank.md", "file is empty"),)


def test_second_run_changes_nothing() -> None:
    use_case, _, repo = make(FILES)
    first = use_case.run()
    saves_before = list(repo.saves)
    second = use_case.run()
    assert (second.created, second.updated, second.unchanged) == (0, 0, 3)
    assert repo.saves == saves_before
    assert second.corpus_hash == first.corpus_hash


def test_only_the_modified_file_is_reparsed() -> None:
    use_case, reader, repo = make(FILES)
    use_case.run()
    repo.saves.clear()
    reader.files["a.md"] = b"# A\n\n- one changed\n"
    report = use_case.run()
    assert (report.updated, report.unchanged) == (1, 2)
    assert repo.saves == ["a.md"]


def test_force_reparses_unchanged_files() -> None:
    use_case, _, repo = make(FILES)
    use_case.run()
    repo.saves.clear()
    report = use_case.run(force=True)
    assert report.updated == 3
    assert len(repo.saves) == 3


def test_removed_files_are_deleted_from_the_store() -> None:
    use_case, reader, repo = make(FILES)
    use_case.run()
    del reader.files["b.md"]
    report = use_case.run()
    assert report.removed == 1
    assert "b.md" not in repo.docs


def test_a_failing_file_is_reported_and_never_wipes_good_data() -> None:
    use_case, reader, repo = make(FILES)
    use_case.run()
    good = repo.docs["a.md"]
    reader.files["a.md"] = b"\x00\x01binary now"
    reader.files["new.dat"] = b"\x00\x02also binary"
    report = use_case.run()
    assert {doc for doc, _ in report.failed} == {"a.md", "new.dat"}
    assert repo.docs["a.md"] is good
    assert "new.dat" not in repo.docs
    assert report.unchanged == 2


def test_corpus_hash_changes_when_any_byte_changes() -> None:
    use_case, reader, _ = make(FILES)
    before = use_case.run().corpus_hash
    reader.files["b.md"] = b"# B\n\n- two!\n"
    assert use_case.run().corpus_hash != before


def test_every_run_is_recorded() -> None:
    use_case, _, repo = make(FILES)
    use_case.run()
    use_case.run()
    assert len(repo.runs) == 2
