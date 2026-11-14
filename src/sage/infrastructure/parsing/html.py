"""HTML parser: visible text becomes passages; everything non-visible is captured separately.

Comments, scripts, styles, hidden elements and meta tags are returned as `HiddenSpan`s. They are
never part of the canonical text or any passage, so they cannot be retrieved as normal evidence,
but the injection scanner can still judge them.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup
from bs4.element import Comment, NavigableString, Tag

from sage.domain.documents import HiddenLocation, HiddenSpan, ParsedDocument, PassageKind
from sage.infrastructure.parsing.common import (
    PassageBuilder,
    decode_text,
    normalise_newlines,
    sha256_hex,
)
from sage.infrastructure.parsing.sniff import Format, detect_format

_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_BLOCKS = _HEADINGS | {"p", "li", "pre", "blockquote", "tr", "dt", "dd"}
_NON_VISIBLE_TAGS = ["script", "style", "noscript", "template"]
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.IGNORECASE)


def _is_hidden(tag: Tag) -> bool:
    if tag.has_attr("hidden"):
        return True
    if str(tag.get("aria-hidden", "")).lower() == "true":
        return True
    if tag.name == "input" and str(tag.get("type", "")).lower() == "hidden":
        return True
    return bool(_HIDDEN_STYLE.search(str(tag.get("style", ""))))


def _squash(text: str) -> str:
    return " ".join(text.split())


def _own_text(tag: Tag) -> str:
    """Text that belongs to `tag` itself, excluding nested blocks."""
    parts = [str(child) for child in tag.children if isinstance(child, NavigableString)]
    return _squash(" ".join(parts))


class HtmlParser:
    def supports(self, doc_id: str, raw: bytes) -> bool:
        return detect_format(doc_id, raw) is Format.HTML

    def parse(self, doc_id: str, raw: bytes) -> ParsedDocument:
        source, warnings = decode_text(raw)
        source = normalise_newlines(source)
        soup = BeautifulSoup(source, "lxml")
        hidden: list[HiddenSpan] = []
        metadata: dict[str, str] = {}

        for meta in soup.find_all("meta"):
            name = meta.get("name") or meta.get("property")
            content = meta.get("content")
            if isinstance(name, str) and isinstance(content, str) and content.strip():
                metadata[f"meta.{name.lower()}"] = content.strip()
                hidden.append(HiddenSpan(HiddenLocation.HTML_META, f"{name}: {content.strip()}"))

        title_tag = soup.find("title")
        title_tag_text = _squash(title_tag.get_text()) if isinstance(title_tag, Tag) else ""
        if title_tag_text:
            metadata["title_tag"] = title_tag_text

        for comment in soup.find_all(string=lambda s: isinstance(s, Comment)):
            body = str(comment).strip()
            if body:
                hidden.append(HiddenSpan(HiddenLocation.HTML_COMMENT, body))
            comment.extract()

        for tag in soup.find_all(_NON_VISIBLE_TAGS):
            text = tag.get_text(strip=True)
            if text:
                hidden.append(HiddenSpan(HiddenLocation.HTML_SCRIPT, text))
            tag.decompose()

        for tag in soup.find_all(_is_hidden):
            if tag.parent is None:
                continue  # already removed together with a hidden ancestor
            text = _squash(tag.get_text(" "))
            if text:
                hidden.append(HiddenSpan(HiddenLocation.HTML_HIDDEN_ELEMENT, text))
            tag.decompose()

        head = soup.find("head")
        if isinstance(head, Tag):
            head.decompose()

        builder = PassageBuilder(doc_id)
        parts: list[str] = []
        cursor = 0
        title = ""
        heading_stack: list[tuple[int, str]] = []
        consumed: set[int] = set()

        def emit(kind: PassageKind, text: str) -> None:
            nonlocal cursor
            start, end = cursor, cursor + len(text)
            builder.add(
                kind,
                text,
                char_start=start,
                char_end=end,
                heading_path=tuple(t for _, t in heading_stack),
            )
            parts.append(text)
            cursor = end + 1

        root = soup.body if isinstance(soup.body, Tag) else soup
        for element in root.descendants:
            if not isinstance(element, Tag) or element.name not in _BLOCKS:
                continue
            if id(element) in consumed:
                continue
            if element.name == "tr":
                cells = [_squash(c.get_text(" ")) for c in element.find_all(["th", "td"])]
                row = " | ".join(c for c in cells if c)
                consumed.update(id(d) for d in element.descendants if isinstance(d, Tag))
                if row:
                    emit(PassageKind.TABLE_ROW, row)
                continue
            has_nested_block = element.find(list(_BLOCKS)) is not None
            text = _own_text(element) if has_nested_block else _squash(element.get_text(" "))
            if not text:
                continue
            if element.name in _HEADINGS:
                level = int(element.name[1])
                while heading_stack and heading_stack[-1][0] >= level:
                    heading_stack.pop()
                heading_stack.append((level, text))
                if level == 1 and not title:
                    title = text
                    emit(PassageKind.TITLE, text)
                else:
                    parts.append(text)
                    cursor += len(text) + 1
            elif element.name == "li":
                emit(PassageKind.LIST_ITEM, text)
            else:
                emit(PassageKind.PARAGRAPH, text)

        canonical = "\n".join(parts)
        return ParsedDocument(
            doc_id=doc_id,
            title=title or title_tag_text,
            format=Format.HTML.value,
            canonical_text=canonical,
            passages=builder.passages,
            content_hash=sha256_hex(raw),
            raw_text=source,
            hidden_spans=tuple(hidden),
            metadata=metadata,
            warnings=tuple(warnings),
        )
