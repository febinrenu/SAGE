"""PDF parser: extract the text layer, then parse it like Markdown.

Exported PDFs carry a title line (often with an "(updated YYYY-MM-DD)" suffix) followed by
Markdown-style headings. A PDF without a text layer is returned as an empty document with a
warning, never as a crash.
"""

from __future__ import annotations

import io
import logging

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from sage.domain.documents import ParsedDocument
from sage.domain.errors import ParseError
from sage.infrastructure.parsing.common import normalise_newlines, sha256_hex
from sage.infrastructure.parsing.markdown import parse_markdown_text
from sage.infrastructure.parsing.sniff import Format, detect_format

logging.getLogger("pypdf").setLevel(logging.ERROR)


class PdfParser:
    def supports(self, doc_id: str, raw: bytes) -> bool:
        return detect_format(doc_id, raw) is Format.PDF

    def parse(self, doc_id: str, raw: bytes) -> ParsedDocument:
        try:
            reader = PdfReader(io.BytesIO(raw))
            pages = [page.extract_text() or "" for page in reader.pages]
        except (PyPdfError, ValueError, KeyError, OSError) as exc:
            raise ParseError(f"{doc_id}: cannot read PDF ({exc})") from exc

        text = normalise_newlines("\n".join(pages)).strip()
        digest = sha256_hex(raw)
        if not text:
            return ParsedDocument(
                doc_id=doc_id,
                title="",
                format=Format.PDF.value,
                canonical_text="",
                passages=(),
                content_hash=digest,
                warnings=("PDF has no extractable text layer",),
            )
        return parse_markdown_text(
            doc_id,
            text,
            content_hash=digest,
            fmt=Format.PDF.value,
            first_line_is_title=True,
        )
