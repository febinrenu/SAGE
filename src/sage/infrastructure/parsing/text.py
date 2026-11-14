"""Plain-text parser: forum threads (one passage per post) and plain or internal notes."""

from __future__ import annotations

import re

from sage.domain.documents import ParsedDocument, PassageKind
from sage.infrastructure.parsing.common import (
    PassageBuilder,
    decode_text,
    line_offsets,
    normalise_newlines,
    parse_iso_date,
    sha256_hex,
    strip_list_marker,
)
from sage.infrastructure.parsing.sniff import Format, detect_format

_POST_HEADER = re.compile(r"^\[(?P<author>[^\]]+?) · (?P<date>\d{4}-\d{2}-\d{2})\]\s*$")
_UNDERLINE = re.compile(r"^[=\-]{3,}\s*$")
_HEADER_FIELD = re.compile(r"^(?P<key>[A-Za-z][A-Za-z ]{1,30}):\s*(?P<value>\S.*)$")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")


def _meta_key(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.strip().lower()).strip("_")


class TextParser:
    def supports(self, doc_id: str, raw: bytes) -> bool:
        return detect_format(doc_id, raw) is Format.TEXT

    def parse(self, doc_id: str, raw: bytes) -> ParsedDocument:
        text, warnings = decode_text(raw)
        canonical = normalise_newlines(text)
        lines = canonical.split("\n")
        offsets = line_offsets(canonical)
        builder = PassageBuilder(doc_id)
        metadata: dict[str, str] = {}

        def line_end(index: int) -> int:
            return offsets[index] + len(lines[index])

        first = next((i for i, ln in enumerate(lines) if ln.strip()), None)
        if first is None:
            return self._result(doc_id, "", canonical, raw, builder, metadata, warnings)

        title = lines[first].strip()
        builder.add(
            PassageKind.TITLE,
            title,
            char_start=offsets[first],
            char_end=line_end(first),
            heading_path=(title,),
        )
        cursor = first + 1
        if cursor < len(lines) and _UNDERLINE.match(lines[cursor]):
            cursor += 1

        # Header block: "Key: value" lines right after the title, up to the first blank line.
        scan = cursor
        while scan < len(lines) and not lines[scan].strip():
            scan += 1
        while scan < len(lines) and lines[scan].strip():
            field = _HEADER_FIELD.match(lines[scan])
            if field is None or _POST_HEADER.match(lines[scan]):
                break
            metadata[_meta_key(field.group("key"))] = field.group("value").strip()
            scan += 1
        cursor = max(cursor, scan)

        if any(_POST_HEADER.match(ln) for ln in lines[cursor:]):
            self._add_posts(builder, lines, offsets, cursor, title)
        else:
            self._add_blocks(builder, lines, offsets, cursor, title)

        return self._result(doc_id, title, canonical, raw, builder, metadata, warnings)

    @staticmethod
    def _add_posts(
        builder: PassageBuilder,
        lines: list[str],
        offsets: list[int],
        start: int,
        title: str,
    ) -> None:
        headers = [i for i in range(start, len(lines)) if _POST_HEADER.match(lines[i])]
        for position, header_index in enumerate(headers):
            stop = headers[position + 1] if position + 1 < len(headers) else len(lines)
            match = _POST_HEADER.match(lines[header_index])
            if match is None:  # unreachable: `headers` only holds matching lines
                continue
            body_lines = lines[header_index + 1 : stop]
            while body_lines and not body_lines[-1].strip():
                body_lines.pop()
            last_line = header_index + len(body_lines)
            builder.add(
                PassageKind.FORUM_POST,
                "\n".join(body_lines),
                char_start=offsets[header_index],
                char_end=offsets[last_line] + len(lines[last_line]),
                heading_path=(title,),
                author=match.group("author").strip(),
                posted_at=parse_iso_date(match.group("date")),
            )

    @staticmethod
    def _add_blocks(
        builder: PassageBuilder,
        lines: list[str],
        offsets: list[int],
        start: int,
        title: str,
    ) -> None:
        index = start
        while index < len(lines):
            if not lines[index].strip():
                index += 1
                continue
            if _LIST_ITEM.match(lines[index]):
                builder.add(
                    PassageKind.LIST_ITEM,
                    strip_list_marker(lines[index]),
                    char_start=offsets[index],
                    char_end=offsets[index] + len(lines[index]),
                    heading_path=(title,),
                )
                index += 1
                continue
            block_end = index
            while (
                block_end + 1 < len(lines)
                and lines[block_end + 1].strip()
                and not _LIST_ITEM.match(lines[block_end + 1])
            ):
                block_end += 1
            builder.add(
                PassageKind.PARAGRAPH,
                "\n".join(lines[index : block_end + 1]),
                char_start=offsets[index],
                char_end=offsets[block_end] + len(lines[block_end]),
                heading_path=(title,),
            )
            index = block_end + 1

    @staticmethod
    def _result(
        doc_id: str,
        title: str,
        canonical: str,
        raw: bytes,
        builder: PassageBuilder,
        metadata: dict[str, str],
        warnings: list[str],
    ) -> ParsedDocument:
        return ParsedDocument(
            doc_id=doc_id,
            title=title,
            format=Format.TEXT.value,
            canonical_text=canonical,
            passages=builder.passages,
            content_hash=sha256_hex(raw),
            raw_text=canonical,
            metadata=metadata,
            warnings=tuple(warnings),
        )
