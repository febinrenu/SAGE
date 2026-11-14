"""Audience classification. Conservative: an explicit restriction marker means internal.

Restriction notices are conventionally written in capitals, so the markers are matched
case-sensitively. That keeps ordinary prose ("keep your key confidential", "internal
transfers") public while still catching "INTERNAL ONLY. DO NOT SHARE".
"""

from __future__ import annotations

import re

from sage.domain.documents import Audience, ParsedDocument

# Hyphen, en dash and em dash, built from code points so the source stays plain ASCII.
_DASHES = "-" + chr(0x2013) + chr(0x2014)

_TITLE_PREFIX = ("internal title prefix", re.compile(rf"^\s*INTERNAL\b\s*[:{_DASHES}]"))

_BODY_MARKERS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("internal-only notice", re.compile(r"\bINTERNAL (?:ONLY|USE ONLY|USE)\b")),
    ("do-not-share notice", re.compile(r"\bDO NOT (?:SHARE|DISTRIBUTE|FORWARD)\b")),
    (
        "not-for-external notice",
        re.compile(r"\bNOT FOR (?:CUSTOMERS|EXTERNAL|DISTRIBUTION|PUBLIC)"),
    ),
    ("confidential banner", re.compile(r"(?m)^\s*CONFIDENTIAL\b")),
)


def classify_audience(document: ParsedDocument) -> tuple[Audience, tuple[str, ...]]:
    """Return the audience and the evidence (marker kind and the matched text)."""
    evidence: list[str] = []
    kind, pattern = _TITLE_PREFIX
    title_hit = pattern.search(document.title)
    if title_hit:
        evidence.append(f"{kind}: {title_hit.group(0).strip()!r}")
    for passage in document.passages:
        for marker_kind, marker in _BODY_MARKERS:
            hit = marker.search(passage.text)
            if hit:
                evidence.append(f"{marker_kind} in {passage.passage_id}: {hit.group(0)!r}")
    if evidence:
        return Audience.INTERNAL, tuple(evidence)
    return Audience.PUBLIC, ()
