"""CSV parser: header plus rows, one passage per row.

Each row is rendered as `column: value; column: value` so a passage is readable and citable on its
own, while every cell value stays verbatim inside the passage text.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import PurePosixPath

from sage.domain.documents import ParsedDocument, PassageKind
from sage.infrastructure.parsing.common import (
    PassageBuilder,
    decode_text,
    line_offsets,
    normalise_newlines,
    sha256_hex,
)
from sage.infrastructure.parsing.sniff import Format, detect_format


class CsvParser:
    def supports(self, doc_id: str, raw: bytes) -> bool:
        return detect_format(doc_id, raw) is Format.CSV

    def parse(self, doc_id: str, raw: bytes) -> ParsedDocument:
        text, warnings_list = decode_text(raw)
        warnings = list(warnings_list)
        canonical = normalise_newlines(text)
        offsets = line_offsets(canonical)
        lines = canonical.split("\n")
        title = re.sub(r"[-_]+", " ", PurePosixPath(doc_id).stem).strip()
        builder = PassageBuilder(doc_id)
        metadata: dict[str, str] = {}

        reader = csv.reader(io.StringIO(canonical))
        header: list[str] | None = None
        previous_line = 0
        for row in reader:
            first_line, last_line = previous_line, reader.line_num
            previous_line = last_line
            if not any(cell.strip() for cell in row):
                continue
            if header is None:
                header = [cell.strip() for cell in row]
                metadata["columns"] = ", ".join(header)
                continue
            if len(row) != len(header):
                warnings.append(
                    f"row at line {first_line + 1} has {len(row)} cells, expected {len(header)}"
                )
            cells = [
                f"{name}: {value.strip()}"
                for name, value in zip(header, row, strict=False)
                if value.strip()
            ]
            end_line = min(last_line, len(lines)) - 1
            builder.add(
                PassageKind.TABLE_ROW,
                "; ".join(cells),
                char_start=offsets[first_line],
                char_end=offsets[end_line] + len(lines[end_line]),
                heading_path=(title,),
            )

        return ParsedDocument(
            doc_id=doc_id,
            title=title,
            format=Format.CSV.value,
            canonical_text=canonical,
            passages=builder.passages,
            content_hash=sha256_hex(raw),
            raw_text=canonical,
            metadata=metadata,
            warnings=tuple(warnings),
        )
