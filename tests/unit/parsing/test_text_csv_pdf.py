"""Forum threads, plain and internal notes, CSV tables and PDFs."""

from __future__ import annotations

from datetime import date

import pytest

from sage.domain.documents import PassageKind
from sage.domain.errors import ParseError
from sage.infrastructure.parsing.csv_table import CsvParser
from sage.infrastructure.parsing.pdf import PdfParser
from sage.infrastructure.parsing.text import TextParser
from tests.unit.parsing.pdf_factory import make_pdf

THREAD = """How fast are widgets?
=====================
Last updated: 2024-05-02

[alice · 2024-05-01]
Seems slow to me.
Is that normal?

[bob · 2024-05-02]
It is 3 seconds per widget.
"""

NOTE = """INTERNAL: Escalation rules
==========================
Last updated: 2025-12-15

INTERNAL ONLY. DO NOT SHARE.

- Tier 1 can approve small credits.
- Tier 2 can approve more.

A closing paragraph
that spans two lines.
"""


def test_each_forum_post_is_a_passage_with_author_and_date() -> None:
    doc = TextParser().parse("t.txt", THREAD.encode())
    posts = [p for p in doc.passages if p.kind is PassageKind.FORUM_POST]
    assert [(p.author, p.posted_at) for p in posts] == [
        ("alice", date(2024, 5, 1)),
        ("bob", date(2024, 5, 2)),
    ]
    assert posts[0].text == "Seems slow to me.\nIs that normal?"
    assert doc.title == "How fast are widgets?"
    assert doc.metadata["last_updated"] == "2024-05-02"
    assert doc.passages[0].kind is PassageKind.TITLE


def test_forum_post_ranges_contain_the_post_text() -> None:
    doc = TextParser().parse("t.txt", THREAD.encode())
    for post in (p for p in doc.passages if p.kind is PassageKind.FORUM_POST):
        assert post.text in doc.canonical_text[post.char_start : post.char_end]


def test_plain_notes_split_into_list_items_and_paragraphs() -> None:
    doc = TextParser().parse("n.txt", NOTE.encode())
    kinds = [p.kind for p in doc.passages]
    assert kinds == [
        PassageKind.TITLE,
        PassageKind.PARAGRAPH,
        PassageKind.LIST_ITEM,
        PassageKind.LIST_ITEM,
        PassageKind.PARAGRAPH,
    ]
    assert doc.passages[1].text == "INTERNAL ONLY. DO NOT SHARE."
    assert doc.passages[-1].text == "A closing paragraph\nthat spans two lines."


def test_csv_rows_are_rendered_with_their_column_names() -> None:
    raw = b'plan,price,fee\nAlpha,10,"2% + 1"\nBeta,20,"1% + 1"\n'
    doc = CsvParser().parse("my-table.csv", raw)
    assert doc.title == "my table"
    assert doc.metadata["columns"] == "plan, price, fee"
    assert [p.text for p in doc.passages] == [
        "plan: Alpha; price: 10; fee: 2% + 1",
        "plan: Beta; price: 20; fee: 1% + 1",
    ]
    assert all(p.kind is PassageKind.TABLE_ROW for p in doc.passages)
    assert "Alpha,10" in doc.canonical_text[doc.passages[0].char_start : doc.passages[0].char_end]


def test_csv_ragged_rows_warn_instead_of_failing() -> None:
    doc = CsvParser().parse("t.csv", b"a,b,c\n1,2\n\n3,4,5\n")
    assert len(doc.passages) == 2
    assert any("expected 3" in w for w in doc.warnings)


def test_pdf_text_layer_is_parsed_like_markdown_with_a_title_line() -> None:
    raw = make_pdf(["Setup guide (updated 2025-05-19)", "## Step 1: Start", "Do the thing."])
    doc = PdfParser().parse("g.pdf", raw)
    assert doc.format == "pdf"
    assert doc.title == "Setup guide (updated 2025-05-19)"
    assert doc.metadata["title_updated"] == "2025-05-19"
    assert doc.passages[0].kind is PassageKind.TITLE
    assert any(p.text == "Do the thing." for p in doc.passages)


def test_pdf_without_a_text_layer_is_empty_with_a_warning() -> None:
    doc = PdfParser().parse("scan.pdf", make_pdf([]))
    assert doc.is_empty
    assert doc.passages == ()
    assert any("text layer" in w for w in doc.warnings)


def test_corrupt_pdf_raises_a_parse_error() -> None:
    with pytest.raises(ParseError):
        PdfParser().parse("bad.pdf", b"%PDF-1.4\nthis is not a real pdf")
