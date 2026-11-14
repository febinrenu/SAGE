"""File-backed content-addressed cache: one small file per (namespace, key)."""

from __future__ import annotations

import os
import re
import tempfile
import time
from pathlib import Path

_SAFE = re.compile(r"[^A-Za-z0-9._-]")


class FileContentCache:
    """Entries are written atomically, so an interrupted run never leaves a partial file."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def _path(self, namespace: str, key: str) -> Path:
        return self._root / _SAFE.sub("_", namespace) / f"{_SAFE.sub('_', key)}.txt"

    def get(self, namespace: str, key: str) -> str | None:
        path = self._path(namespace, key)
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None

    def put(self, namespace: str, key: str, value: str) -> None:
        path = self._path(namespace, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(value)
            self._replace_with_retry(temp_name, path)
        except BaseException:
            Path(temp_name).unlink(missing_ok=True)
            raise

    @staticmethod
    def _replace_with_retry(source: str, target: Path, attempts: int = 8) -> None:
        """On Windows a scanner or indexer can briefly hold a freshly written file."""
        for attempt in range(attempts):
            try:
                os.replace(source, target)
            except PermissionError:
                if attempt == attempts - 1:
                    raise
                time.sleep(0.05 * (attempt + 1))
            else:
                return
