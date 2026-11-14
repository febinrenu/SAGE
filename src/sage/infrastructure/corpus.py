"""Reads the knowledge base from a directory. The KB is read-only fixture data."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sage.application.ports import RawFile


class DirectoryCorpusReader:
    """Yields every regular file under `root`. `doc_id` is the root-relative POSIX path."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def read_all(self) -> Iterator[RawFile]:
        for path in sorted(self._root.rglob("*")):
            if not path.is_file() or any(
                part.startswith(".") for part in path.relative_to(self._root).parts
            ):
                continue
            yield RawFile(doc_id=path.relative_to(self._root).as_posix(), content=path.read_bytes())
