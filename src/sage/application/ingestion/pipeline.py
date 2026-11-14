"""IngestCorpus: read every source file, skip what has not changed, parse and store the rest."""

from __future__ import annotations

import hashlib

from sage.application.ingestion.report import IngestionReport
from sage.application.ports import Clock, CorpusReader, DocumentParser, DocumentRepository
from sage.domain.errors import ParseError


class IngestCorpus:
    """Idempotent and incremental by content hash.

    A document whose bytes are unchanged is skipped. A file that fails to parse is reported and
    leaves any previously stored version in place, so one bad file never wipes good data.
    """

    def __init__(
        self,
        reader: CorpusReader,
        parser: DocumentParser,
        repository: DocumentRepository,
        clock: Clock,
    ) -> None:
        self._reader = reader
        self._parser = parser
        self._repository = repository
        self._clock = clock

    def run(self, *, force: bool = False) -> IngestionReport:
        started_at = self._clock.now()
        files = sorted(self._reader.read_all(), key=lambda f: f.doc_id)

        created = updated = unchanged = empty = 0
        failed: list[tuple[str, str]] = []
        warnings: list[tuple[str, str]] = []
        manifest: list[str] = []
        seen: set[str] = set()

        for file in files:
            digest = hashlib.sha256(file.content).hexdigest()
            manifest.append(f"{file.doc_id}\t{digest}")
            seen.add(file.doc_id)
            existing = self._repository.content_hash(file.doc_id)
            if existing == digest and not force:
                unchanged += 1
                continue
            try:
                parsed = self._parser.parse(file.doc_id, file.content)
            except ParseError as exc:
                failed.append((file.doc_id, str(exc)))
                continue
            self._repository.save_parsed(parsed)
            if existing is None:
                created += 1
            else:
                updated += 1
            if parsed.is_empty:
                empty += 1
            warnings.extend((file.doc_id, message) for message in parsed.warnings)

        stale = [doc_id for doc_id in self._repository.doc_ids() if doc_id not in seen]
        if stale:
            self._repository.delete_documents(stale)

        report = IngestionReport(
            total=len(files),
            created=created,
            updated=updated,
            unchanged=unchanged,
            removed=len(stale),
            empty=empty,
            failed=tuple(failed),
            warnings=tuple(warnings),
            corpus_hash=hashlib.sha256("\n".join(manifest).encode("utf-8")).hexdigest(),
        )
        self._repository.record_run(report, started_at, self._clock.now())
        return report
