"""Markdown parsing: structure, metadata, dated entries, offsets and edge cases."""

from __future__ import annotations

from datetime import date

from sage.domain.documents import ParsedDocument, PassageKind
from sage.infrastructure.parsing.markdown import MarkdownParser

DOC = """# Widget limits

_Section: Reference_ · _Last updated: 2026-01-02_

Widgets can be created in bulk.

## Sizes

- Small widgets hold 10 items.
- Large widgets hold 50 items.

1. Open the panel.
2. Press the button.
"""


def parse(text: str, doc_id: str = "a.md") -> ParsedDocument:
    return MarkdownParser().parse(doc_id, text.encode("utf-8"))


def test_title_metadata_and_passage_kinds() -> None:
    doc = parse(DOC)
    assert doc.title == "Widget limits"
    assert doc.metadata == {"section": "Reference", "last_updated": "2026-01-02"}
    kinds = [p.kind for p in doc.passages]
    assert kinds == [
        PassageKind.TITLE,
        PassageKind.PARAGRAPH,
        PassageKind.LIST_ITEM,
        PassageKind.LIST_ITEM,
        PassageKind.LIST_ITEM,
        PassageKind.LIST_ITEM,
    ]


def test_the_metadata_line_is_not_a_passage() -> None:
    doc = parse(DOC)
    assert not any("Last updated" in p.text for p in doc.passages)


def test_list_markers_are_stripped_and_heading_path_is_kept() -> None:
    doc = parse(DOC)
    small = next(p for p in doc.passages if p.text.startswith("Small"))
    assert small.text == "Small widgets hold 10 items."
    assert small.heading_path == ("Widget limits", "Sizes")
    numbered = next(p for p in doc.passages if p.text.startswith("Open"))
    assert numbered.text == "Open the panel."


def test_ids_are_stable_and_ordered() -> None:
    doc = parse(DOC, doc_id="folder/page.md")
    assert [p.passage_id for p in doc.passages][:3] == [
        "folder/page.md#p000",
        "folder/page.md#p001",
        "folder/page.md#p002",
    ]
    again = parse(DOC, doc_id="folder/page.md")
    assert [p.content_hash for p in doc.passages] == [p.content_hash for p in again.passages]


def test_offsets_point_into_the_canonical_text() -> None:
    doc = parse(DOC)
    for passage in doc.passages:
        window = doc.canonical_text[passage.char_start : passage.char_end]
        assert passage.text in window


def test_dated_sections_become_one_passage_each() -> None:
    text = (
        "# Log\n\n_Section: Log_ · _Last updated: 2026-03-01_\n\n"
        "## 2026-03-01\nLimit rises from 5 to 10.\n\n"
        "## 2026-01-15\nFeature removed.\nIt now returns an error.\n"
    )
    doc = parse(text)
    entries = [p for p in doc.passages if p.kind is PassageKind.CHANGELOG_ENTRY]
    assert [e.entry_date for e in entries] == [date(2026, 3, 1), date(2026, 1, 15)]
    assert entries[0].text == "Limit rises from 5 to 10."
    assert entries[1].text == "Feature removed.\nIt now returns an error."
    assert entries[1].heading_path == ("Log", "2026-01-15")


def test_invalid_dates_do_not_open_an_entry() -> None:
    doc = parse("# T\n\n## 2026-13-45\nNot a date.\n\n- item\n")
    assert not any(p.kind is PassageKind.CHANGELOG_ENTRY for p in doc.passages)
    assert any(p.kind is PassageKind.LIST_ITEM for p in doc.passages)


def test_undated_document_has_no_date_metadata() -> None:
    doc = parse("# Old guide\n\nSome text here.\n")
    assert "last_updated" not in doc.metadata


def test_crlf_and_bom_are_normalised() -> None:
    raw = "﻿# Title\r\n\r\n- one\r\n- two\r\n".encode()
    doc = MarkdownParser().parse("a.md", raw)
    assert "\r" not in doc.canonical_text
    assert not doc.canonical_text.startswith("﻿")
    assert [p.text for p in doc.passages if p.kind is PassageKind.LIST_ITEM] == ["one", "two"]


def test_code_blocks_and_tables_are_kept_not_dropped() -> None:
    text = "# T\n\n```\ncurl /v2/x\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n"
    doc = parse(text)
    assert any("curl /v2/x" in p.text for p in doc.passages)
    rows = [p.text for p in doc.passages if p.kind is PassageKind.TABLE_ROW]
    assert "1 | 2" in rows


def test_very_long_line_is_a_single_passage() -> None:
    long_line = "word " * 20000
    doc = parse(f"# T\n\n{long_line}\n")
    paragraph = next(p for p in doc.passages if p.kind is PassageKind.PARAGRAPH)
    assert len(paragraph.text) > 90000


def test_metadata_like_text_later_in_the_document_stays_a_paragraph() -> None:
    doc = parse("# T\n\n_Section: A_ · _Last updated: 2026-01-01_\n\n_Note: kept as text_\n")
    assert doc.metadata["section"] == "A"
    assert any(p.text == "_Note: kept as text_" for p in doc.passages)
