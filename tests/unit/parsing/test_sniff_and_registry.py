"""Format sniffing and the composite parser's failure modes."""

from __future__ import annotations

import pytest

from sage.domain.errors import ParseError
from sage.infrastructure.parsing.registry import default_parser
from sage.infrastructure.parsing.sniff import Format, detect_format
from tests.unit.parsing.pdf_factory import make_pdf


@pytest.mark.parametrize(
    ("doc_id", "raw", "expected"),
    [
        ("x.bin", make_pdf(["hi"]), Format.PDF),
        ("x.txt", b"<!DOCTYPE html><html><body>hi</body></html>", Format.HTML),
        ("x.md", b"<html><body>html in a .md file</body></html>", Format.HTML),
        ("x.csv", b"a,b\n1,2\n", Format.CSV),
        ("x.csv", b"just one column of words\n", Format.TEXT),
        ("x.md", b"plain words, no heading", Format.MARKDOWN),
        ("x.txt", b"# Heading\n\nbody", Format.MARKDOWN),
        ("x.txt", b"Title\n=====\nbody", Format.TEXT),
        ("x", b"no extension at all", Format.TEXT),
    ],
)
def test_the_bytes_decide_not_the_extension(doc_id: str, raw: bytes, expected: Format) -> None:
    assert detect_format(doc_id, raw) is expected


def test_binary_content_is_unsupported() -> None:
    assert detect_format("x.dat", b"\x00\x01\x02\x03binary") is None
    with pytest.raises(ParseError, match="unsupported"):
        default_parser().parse("x.dat", b"\x00\x01\x02\x03binary")


def test_empty_and_whitespace_files_are_empty_documents_not_errors() -> None:
    for raw in (b"", b"  \n\t\n"):
        doc = default_parser().parse("e.md", raw)
        assert doc.is_empty
        assert doc.passages == ()
        assert doc.warnings == ("file is empty",)


def test_legacy_encoding_is_decoded_with_a_warning() -> None:
    raw = "# Café prices\n\n- 5 €\n".encode("cp1252")
    doc = default_parser().parse("c.md", raw)
    assert doc.title == "Café prices"
    assert any("cp1252" in w for w in doc.warnings)


def test_utf8_bom_is_removed_without_warning() -> None:
    doc = default_parser().parse("b.md", b"\xef\xbb\xbf# Title\n\n- item\n")
    assert doc.title == "Title"
    assert doc.warnings == ()


def test_content_hash_is_the_sha256_of_the_source_bytes() -> None:
    import hashlib

    raw = b"# T\n\n- a\n"
    assert default_parser().parse("a.md", raw).content_hash == hashlib.sha256(raw).hexdigest()
