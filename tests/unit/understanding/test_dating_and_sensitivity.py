"""Dates come only from structure; audience comes only from explicit restriction markers."""

from __future__ import annotations

from datetime import date

import pytest

from sage.application.understanding.dating import extract_date_info
from sage.application.understanding.sensitivity import classify_audience
from sage.domain.documents import Audience, DateSource, ParsedDocument
from sage.infrastructure.parsing.registry import default_parser


def parse(doc_id: str, text: str) -> ParsedDocument:
    return default_parser().parse(doc_id, text.encode("utf-8"))


def test_labelled_last_updated_wins() -> None:
    doc = parse("a.md", "# T\n\n_Section: S_ · _Last updated: 2026-02-03_\n\n- x\n")
    info = extract_date_info(doc)
    assert (info.stated_date, info.source) == (date(2026, 2, 3), DateSource.LABELLED_LAST_UPDATED)
    assert info.confidence == 1.0
    assert info.is_dated


def test_html_meta_date() -> None:
    html = (
        '<html><head><meta name="last-modified" content="2025-10-09"></head>'
        "<body><h1>T</h1></body></html>"
    )
    info = extract_date_info(parse("a.html", html))
    assert (info.stated_date, info.source) == (date(2025, 10, 9), DateSource.HTML_META)


def test_title_suffix_date_for_exported_documents() -> None:
    info = extract_date_info(parse("a.md", "# Guide (updated 2025-05-19)\n\n- x\n"))
    assert info.stated_date is None  # a Markdown H1 suffix is not a recognised structural cue
    from tests.unit.parsing.pdf_factory import make_pdf

    pdf = default_parser().parse("a.pdf", make_pdf(["Guide (updated 2025-05-19)", "## S", "Text."]))
    got = extract_date_info(pdf)
    assert (got.stated_date, got.source) == (date(2025, 5, 19), DateSource.TITLE_SUFFIX)


def test_entry_and_post_dates_are_a_lower_confidence_fallback() -> None:
    changelog = parse("c.md", "# Log\n\n## 2026-03-01\nA.\n\n## 2025-01-01\nB.\n")
    info = extract_date_info(changelog)
    assert (info.stated_date, info.source, info.confidence) == (
        date(2026, 3, 1),
        DateSource.ENTRY_DATES,
        0.8,
    )
    thread = parse("t.txt", "Q?\n==\n\n[a · 2024-01-02]\nx\n\n[b · 2024-03-04]\ny\n")
    assert extract_date_info(thread).source is DateSource.POST_DATES


def test_a_document_with_no_cue_is_undated_not_guessed() -> None:
    info = extract_date_info(parse("u.md", "# Old guide\n\n- Something stays true.\n"))
    assert info.stated_date is None
    assert info.source is DateSource.NONE
    assert not info.is_dated


def test_effective_dates_need_a_cue_word() -> None:
    doc = parse(
        "e.md",
        "# T\n\nFrom 1 March 2025, Basic becomes Starter.\n\n- Since 2026-06-01 the cap applies.\n"
        "- The 2024-02-02 release was big.\n- Founded on 5 May 2020 in a garage.\n",
    )
    assert extract_date_info(doc).effective_dates == (
        date(2020, 5, 5),
        date(2025, 3, 1),
        date(2026, 6, 1),
    )


def test_invalid_calendar_dates_are_ignored() -> None:
    doc = parse(
        "i.md", "# T\n\n_Section: S_ · _Last updated: 2026-02-31_\n\n- since 2026-13-01 yes\n"
    )
    info = extract_date_info(doc)
    assert info.stated_date is None
    assert info.effective_dates == ()


@pytest.mark.parametrize(
    "text",
    [
        "# Rules\n\nINTERNAL ONLY. DO NOT SHARE WITH CUSTOMERS.\n",
        "# Plan\n\nThis is NOT FOR CUSTOMERS.\n",
        "# Memo\n\nCONFIDENTIAL\n\n- details\n",
    ],
)
def test_explicit_markers_make_a_document_internal(text: str) -> None:
    audience, evidence = classify_audience(parse("m.md", text))
    assert audience is Audience.INTERNAL
    assert evidence


def test_title_prefix_makes_a_document_internal() -> None:
    audience, evidence = classify_audience(parse("m.txt", "INTERNAL: Credit rules\n====\n\n- a\n"))
    assert audience is Audience.INTERNAL
    assert "internal title prefix" in evidence[0]


@pytest.mark.parametrize(
    "text",
    [
        "# Keys\n\n- Keep your key confidential.\n- Internal transfers take one day.\n",
        "# Sharing\n\nYou may share this page with your team.\n",
        "# Privacy\n\nWe do not share your data with third parties.\n",
    ],
)
def test_ordinary_prose_stays_public(text: str) -> None:
    audience, evidence = classify_audience(parse("p.md", text))
    assert audience is Audience.PUBLIC
    assert evidence == ()
