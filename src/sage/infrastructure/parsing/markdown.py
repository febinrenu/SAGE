"""Markdown parser. Also used for PDF text, which is exported from Markdown-like sources.

One passage per list item, paragraph, code block, table row, forum-style entry or dated section.
A level-2 heading that is an ISO date opens a dated entry: its whole body becomes one passage
(this is how a changelog is recognised, by structure and not by name).
"""

from __future__ import annotations

import re

from markdown_it import MarkdownIt
from markdown_it.token import Token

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

_META_LINE = re.compile(r"^_[^_\n]+?: .+?_(?: · _[^_\n]+?: .+?_)*$")
_META_ITEM = re.compile(r"_([^_\n]+?): (.+?)_(?= · _|$)")
_TITLE_UPDATED = re.compile(r"\(updated (\d{4}-\d{2}-\d{2})\)")
_ENTRY_LEVEL = 2


def _meta_key(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.strip().lower()).strip("_")


class MarkdownParser:
    def supports(self, doc_id: str, raw: bytes) -> bool:
        return detect_format(doc_id, raw) is Format.MARKDOWN

    def parse(self, doc_id: str, raw: bytes) -> ParsedDocument:
        text, warnings = decode_text(raw)
        return parse_markdown_text(
            doc_id,
            normalise_newlines(text),
            content_hash=sha256_hex(raw),
            fmt=Format.MARKDOWN.value,
            warnings=tuple(warnings),
        )


def parse_markdown_text(
    doc_id: str,
    canonical: str,
    *,
    content_hash: str,
    fmt: str,
    warnings: tuple[str, ...] = (),
    first_line_is_title: bool = False,
) -> ParsedDocument:
    lines = canonical.split("\n")
    offsets = line_offsets(canonical)
    builder = PassageBuilder(doc_id)
    metadata: dict[str, str] = {}
    title = ""

    def span(start_line: int, end_line: int) -> tuple[int, int, str]:
        """Source text and character range for lines [start_line, end_line)."""
        start = offsets[start_line] if start_line < len(offsets) else len(canonical)
        stop = offsets[end_line] if end_line < len(offsets) else len(canonical)
        chunk = canonical[start:stop]
        stripped = chunk.rstrip()
        return start, start + len(stripped), stripped

    if first_line_is_title and lines and lines[0].strip() and not lines[0].lstrip().startswith("#"):
        title = lines[0].strip()
        start, end, _ = span(0, 1)
        builder.add(PassageKind.TITLE, title, char_start=start, char_end=end, heading_path=(title,))
        updated = _TITLE_UPDATED.search(title)
        if updated:
            metadata["title_updated"] = updated.group(1)

    tokens: list[Token] = MarkdownIt("commonmark").enable("table").parse(canonical)
    heading_stack: list[tuple[int, str]] = []
    entry: tuple[str, int, tuple[str, ...]] | None = None  # (iso date, body start line, path)
    list_depth = 0

    def heading_path() -> tuple[str, ...]:
        return tuple(text for _, text in heading_stack)

    def flush_entry(end_line: int) -> None:
        nonlocal entry
        if entry is None:
            return
        iso, body_start, path = entry
        start, end, body = span(body_start, end_line)
        builder.add(
            PassageKind.CHANGELOG_ENTRY,
            body,
            char_start=start,
            char_end=end,
            heading_path=path,
            entry_date=parse_iso_date(iso),
        )
        entry = None

    for index, token in enumerate(tokens):
        kind = token.type
        if kind in {"bullet_list_open", "ordered_list_open"}:
            list_depth += 1
            continue
        if kind in {"bullet_list_close", "ordered_list_close"}:
            list_depth -= 1
            continue

        if kind == "heading_open" and token.map:
            level = int(token.tag[1])
            heading_text = tokens[index + 1].content.strip()
            if entry is not None and level <= _ENTRY_LEVEL:
                flush_entry(token.map[0])
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading_text))
            if level == 1 and not title:
                title = heading_text
                start, end, _ = span(*token.map)
                builder.add(
                    PassageKind.TITLE,
                    heading_text,
                    char_start=start,
                    char_end=end,
                    heading_path=heading_path(),
                )
            elif level == _ENTRY_LEVEL and parse_iso_date(heading_text) is not None:
                entry = (heading_text, token.map[1], heading_path())
            continue

        if entry is not None or token.map is None:
            continue  # inside a dated entry: the entry is emitted as one passage

        if kind == "paragraph_open" and list_depth == 0:
            start_line, end_line = token.map
            if first_line_is_title and start_line == 0:
                continue  # already emitted as the title
            start, end, text = span(start_line, end_line)
            if _META_LINE.match(text) and not metadata_seen(metadata):
                for label, value in _META_ITEM.findall(text):
                    metadata[_meta_key(label)] = value.strip()
                continue
            builder.add(
                PassageKind.PARAGRAPH,
                text,
                char_start=start,
                char_end=end,
                heading_path=heading_path(),
            )
        elif kind == "list_item_open":
            first = tokens[index + 1] if index + 1 < len(tokens) else None
            line_map = first.map if first is not None and first.map else token.map
            start, end, text = span(*line_map)
            first_line, _, rest = text.partition("\n")
            item_text = strip_list_marker(first_line) + (f"\n{rest}" if rest else "")
            builder.add(
                PassageKind.LIST_ITEM,
                item_text,
                char_start=start,
                char_end=end,
                heading_path=heading_path(),
            )
        elif kind in {"fence", "code_block"} and list_depth == 0:
            start, end, text = span(*token.map)
            builder.add(
                PassageKind.PARAGRAPH,
                text,
                char_start=start,
                char_end=end,
                heading_path=heading_path(),
            )
        elif kind == "tr_open":
            start, end, text = span(*token.map)
            row = " | ".join(cell.strip() for cell in text.strip("|").split("|"))
            builder.add(
                PassageKind.TABLE_ROW,
                row,
                char_start=start,
                char_end=end,
                heading_path=heading_path(),
            )

    flush_entry(len(lines))

    if not title:
        first_text = next((ln.strip() for ln in lines if ln.strip()), "")
        title = first_text.lstrip("# ").strip()

    return ParsedDocument(
        doc_id=doc_id,
        title=title,
        format=fmt,
        canonical_text=canonical,
        passages=builder.passages,
        content_hash=content_hash,
        raw_text=canonical,
        metadata=metadata,
        warnings=warnings,
    )


def metadata_seen(metadata: dict[str, str]) -> bool:
    """The structural metadata line appears once, right after the title."""
    return bool(metadata)
