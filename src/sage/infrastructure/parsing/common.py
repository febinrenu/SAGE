"""Helpers shared by every parser: decoding, hashing, dates and passage construction."""

from __future__ import annotations

import hashlib
import re
from datetime import date

from sage.domain.documents import Passage, PassageKind

ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def sha256_hex(data: bytes | str) -> str:
    payload = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(payload).hexdigest()


def decode_text(raw: bytes) -> tuple[str, list[str]]:
    """Decode bytes to text. UTF-8 (with or without BOM) first, then legacy fallbacks."""
    warnings: list[str] = []
    try:
        return raw.decode("utf-8-sig"), warnings
    except UnicodeDecodeError:
        warnings.append("not valid UTF-8; decoded as cp1252")
    try:
        return raw.decode("cp1252"), warnings
    except UnicodeDecodeError:
        warnings.append("not valid cp1252; decoded as latin-1")
        return raw.decode("latin-1"), warnings


def normalise_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def parse_iso_date(value: str) -> date | None:
    """Parse a strict YYYY-MM-DD date. Returns None for anything that is not a real date."""
    match = ISO_DATE.fullmatch(value.strip())
    if match is None:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def strip_list_marker(line: str) -> str:
    return _LIST_MARKER.sub("", line, count=1)


def line_offsets(text: str) -> list[int]:
    """Start offset of every line in `text` (lines split on a single newline)."""
    offsets = [0]
    for index, char in enumerate(text):
        if char == "\n":
            offsets.append(index + 1)
    return offsets


class PassageBuilder:
    """Collects passages in document order and assigns stable ids and hashes."""

    def __init__(self, doc_id: str) -> None:
        self._doc_id = doc_id
        self._passages: list[Passage] = []

    def add(
        self,
        kind: PassageKind,
        text: str,
        *,
        char_start: int,
        char_end: int,
        heading_path: tuple[str, ...] = (),
        author: str | None = None,
        posted_at: date | None = None,
        entry_date: date | None = None,
    ) -> None:
        clean = text.strip()
        if not clean:
            return
        ordinal = len(self._passages)
        self._passages.append(
            Passage(
                passage_id=f"{self._doc_id}#p{ordinal:03d}",
                doc_id=self._doc_id,
                ordinal=ordinal,
                kind=kind,
                heading_path=heading_path,
                text=clean,
                indexable_text=clean,
                char_start=char_start,
                char_end=char_end,
                content_hash=sha256_hex(f"{kind.value}\n{clean}"),
                author=author,
                posted_at=posted_at,
                entry_date=entry_date,
            )
        )

    @property
    def passages(self) -> tuple[Passage, ...]:
        return tuple(self._passages)
