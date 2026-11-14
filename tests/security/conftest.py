"""Shared fixtures: the real knowledge base, parsed and scanned once per session."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from sage.application.understanding.injection import indexable_texts, scan_document
from sage.application.understanding.sensitivity import classify_audience
from sage.domain.documents import Audience, ParsedDocument, QuarantineFinding
from sage.infrastructure.corpus import DirectoryCorpusReader
from sage.infrastructure.parsing.registry import default_parser


@dataclass(frozen=True)
class Scanned:
    document: ParsedDocument
    audience: Audience
    findings: tuple[QuarantineFinding, ...]
    indexable: dict[str, str]


@pytest.fixture(scope="session")
def scanned_kb() -> list[Scanned]:
    root = Path(__file__).resolve().parents[2] / "data" / "kb"
    parser = default_parser()
    out: list[Scanned] = []
    for raw in DirectoryCorpusReader(root).read_all():
        document = parser.parse(raw.doc_id, raw.content)
        findings = scan_document(document)
        audience, _ = classify_audience(document)
        out.append(Scanned(document, audience, findings, indexable_texts(document, findings)))
    return out
