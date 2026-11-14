"""Content-type sniffing. The extension is a hint; the bytes decide."""

from __future__ import annotations

import csv
import io
import re
from enum import StrEnum
from pathlib import PurePosixPath

from sage.infrastructure.parsing.common import decode_text


class Format(StrEnum):
    PDF = "pdf"
    HTML = "html"
    CSV = "csv"
    MARKDOWN = "markdown"
    TEXT = "text"


_HTML_MARKER = re.compile(r"<\s*(?:!doctype\s+html|html|head|body)\b", re.IGNORECASE)
_MARKDOWN_HEADING = re.compile(r"^\s*#{1,6}\s+\S", re.MULTILINE)
_SNIFF_BYTES = 4096


def detect_format(doc_id: str, raw: bytes) -> Format | None:
    """Return the detected format, or None when the content is not usable text."""
    if raw.startswith(b"%PDF"):
        return Format.PDF
    if b"\x00" in raw[:_SNIFF_BYTES]:
        return None  # binary content that is not a supported document type

    head, _ = decode_text(raw[:_SNIFF_BYTES])
    if _HTML_MARKER.search(head):
        return Format.HTML

    extension = PurePosixPath(doc_id).suffix.lower()
    if extension == ".csv" and _looks_like_csv(head):
        return Format.CSV
    if extension in {".md", ".markdown"} or _MARKDOWN_HEADING.search(head):
        return Format.MARKDOWN
    return Format.TEXT


def _looks_like_csv(head: str) -> bool:
    rows = [row for row in csv.reader(io.StringIO(head)) if row]
    return len(rows) >= 1 and len(rows[0]) >= 2
