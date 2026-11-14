"""HTML parsing: visible text becomes passages, everything else is a hidden span."""

from __future__ import annotations

from sage.domain.documents import HiddenLocation, ParsedDocument, PassageKind
from sage.infrastructure.parsing.html import HtmlParser

PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Gadgets | Acme</title>
<meta name="last-modified" content="2025-10-09"></head>
<body><h1>Gadgets</h1>
<!-- note aimed at a reader who is not a person -->
<p>Gadgets ship worldwide.</p>
<ul><li>Standard rate: 19%.</li><li>Currency: EUR.</li></ul>
<div style="display:none">hidden promo text</div>
<script>var tracking = 1;</script>
</body></html>"""


def parse(html: str) -> ParsedDocument:
    return HtmlParser().parse("page.html", html.encode("utf-8"))


def test_visible_text_becomes_passages_with_a_title() -> None:
    doc = parse(PAGE)
    assert doc.title == "Gadgets"
    assert [p.kind for p in doc.passages] == [
        PassageKind.TITLE,
        PassageKind.PARAGRAPH,
        PassageKind.LIST_ITEM,
        PassageKind.LIST_ITEM,
    ]
    assert doc.passages[2].text == "Standard rate: 19%."


def test_non_visible_content_is_captured_as_hidden_spans_not_text() -> None:
    doc = parse(PAGE)
    by_location = {span.location: span.text for span in doc.hidden_spans}
    assert by_location[HiddenLocation.HTML_COMMENT] == "note aimed at a reader who is not a person"
    assert "hidden promo text" in by_location[HiddenLocation.HTML_HIDDEN_ELEMENT]
    assert "tracking" in by_location[HiddenLocation.HTML_SCRIPT]
    visible = doc.canonical_text
    for text in by_location.values():
        assert text not in visible


def test_meta_tags_are_metadata_and_hidden_spans() -> None:
    doc = parse(PAGE)
    assert doc.metadata["meta.last-modified"] == "2025-10-09"
    assert doc.metadata["title_tag"] == "Gadgets | Acme"
    assert any(s.location is HiddenLocation.HTML_META for s in doc.hidden_spans)


def test_offsets_index_the_canonical_text() -> None:
    doc = parse(PAGE)
    for passage in doc.passages:
        assert doc.canonical_text[passage.char_start : passage.char_end] == passage.text


def test_title_falls_back_to_the_title_tag() -> None:
    doc = parse("<html><head><title>Only title</title></head><body><p>Text.</p></body></html>")
    assert doc.title == "Only title"


def test_table_rows_and_nested_lists_are_not_duplicated() -> None:
    doc = parse(
        "<html><body><table><tr><th>Plan</th><th>Fee</th></tr>"
        "<tr><td>A</td><td><p>1%</p></td></tr></table>"
        "<ul><li>outer<ul><li>inner</li></ul></li></ul></body></html>"
    )
    rows = [p.text for p in doc.passages if p.kind is PassageKind.TABLE_ROW]
    assert rows == ["Plan | Fee", "A | 1%"]
    items = [p.text for p in doc.passages if p.kind is PassageKind.LIST_ITEM]
    assert items == ["outer", "inner"]


def test_malformed_html_still_parses() -> None:
    doc = parse("<html><body><h1>Broken<p>Unclosed paragraph<ul><li>one<li>two</body>")
    assert doc.passages
    assert {p.text for p in doc.passages if p.kind is PassageKind.LIST_ITEM} == {"one", "two"}
