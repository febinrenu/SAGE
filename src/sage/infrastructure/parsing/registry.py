"""Composite parser: picks the parser whose sniffed format matches, with explicit failure modes."""

from __future__ import annotations

from collections.abc import Sequence

from sage.application.ports import DocumentParser
from sage.domain.documents import ParsedDocument
from sage.domain.errors import ParseError
from sage.infrastructure.parsing.common import sha256_hex
from sage.infrastructure.parsing.csv_table import CsvParser
from sage.infrastructure.parsing.html import HtmlParser
from sage.infrastructure.parsing.markdown import MarkdownParser
from sage.infrastructure.parsing.pdf import PdfParser
from sage.infrastructure.parsing.text import TextParser


class CompositeParser:
    """Implements `DocumentParser` by delegating to the first parser that supports the bytes."""

    def __init__(self, parsers: Sequence[DocumentParser]) -> None:
        self._parsers = tuple(parsers)

    def supports(self, doc_id: str, raw: bytes) -> bool:
        return bool(raw.strip()) and any(p.supports(doc_id, raw) for p in self._parsers)

    def parse(self, doc_id: str, raw: bytes) -> ParsedDocument:
        if not raw.strip():
            return ParsedDocument(
                doc_id=doc_id,
                title="",
                format="empty",
                canonical_text="",
                passages=(),
                content_hash=sha256_hex(raw),
                warnings=("file is empty",),
            )
        for parser in self._parsers:
            if parser.supports(doc_id, raw):
                try:
                    return parser.parse(doc_id, raw)
                except ParseError:
                    raise
                except Exception as exc:
                    raise ParseError(f"{doc_id}: {type(exc).__name__}: {exc}") from exc
        raise ParseError(f"{doc_id}: unsupported format")


def default_parser() -> CompositeParser:
    return CompositeParser(
        [PdfParser(), HtmlParser(), CsvParser(), TextParser(), MarkdownParser()],
    )
