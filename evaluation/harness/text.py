"""Text normalisation and matching used by the deterministic scorers."""

from __future__ import annotations

import re

# Typographic variants folded to plain ASCII, given as code points so the source stays plain.
_FOLD = {
    0x2013: "-",  # en dash
    0x2014: "-",  # em dash
    0x2011: "-",  # non-breaking hyphen
    0x2019: "'",  # right single quote
    0x2018: "'",  # left single quote
    0x201C: '"',  # left double quote
    0x201D: '"',  # right double quote
    0x00A0: " ",  # no-break space
    0x202F: " ",  # narrow no-break space
}
_TRANSLATE = str.maketrans(_FOLD)

# Words that mark a sentence as describing a past or superseded state rather than the
# current one. A stale value inside such a sentence is not presented as current.
HISTORICAL_MARKERS = (
    "was ",
    "were ",
    "previously",
    "before ",
    "until ",
    "formerly",
    "old ",
    "older",
    "earlier",
    "superseded",
    "deprecated",
    "replaced",
    "changed from",
    "used to",
    "no longer",
    "prior to",
    "legacy",
    "outdated",
    "stale",
    "originally",
    "historical",
)


def normalise(text: str) -> str:
    """Lowercase, fold dashes and quotes, drop thousands separators, join digit groups."""
    value = text.translate(_TRANSLATE).lower()
    value = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", value)
    value = re.sub(r"(?<=\d) (?=\d)", "", value)
    return re.sub(r"\s+", " ", value).strip()


def contains(haystack: str, needle: str) -> bool:
    """Whole-token containment on already-normalised text.

    ``25`` does not match inside ``250``, and ``1%`` does not match inside ``11%``.
    """
    pattern = r"(?<![\w.])" + re.escape(normalise(needle)) + r"(?!\w|\.\d)"
    return re.search(pattern, haystack) is not None


_NEGATOR = re.compile(r"\b(?:not|never|nor|\w+n't|rather than|instead of)\b")
# How far before a value a negation can sit and still apply to it ("is not €99", "does not cost
# €99"). Kept short so a negation elsewhere in the sentence does not excuse the value.
_NEGATION_REACH = 3


def _negated_at(haystack: str, start: int) -> bool:
    words = re.findall(r"[^\s,;:]+", haystack[:start])[-_NEGATION_REACH:]
    return _NEGATOR.search(" ".join(words)) is not None


def asserts(haystack: str, needle: str) -> bool:
    """Whether normalised text states ``needle`` rather than only denying it.

    "Costs €299, not €99" and "not all plans include X" mention the value to rule it out. Any
    occurrence without a negation in the few words before it counts as stating it.
    """
    pattern = r"(?<![\w.])" + re.escape(normalise(needle)) + r"(?!\w|\.\d)"
    return any(not _negated_at(haystack, m.start()) for m in re.finditer(pattern, haystack))


def asserts_pattern(haystack: str, pattern: str) -> bool:
    return any(not _negated_at(haystack, m.start()) for m in re.finditer(pattern, haystack))


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9€\"'(])|\n+|;", text)
    return [p.strip() for p in parts if p.strip()]


def is_historical(normalised_sentence: str) -> bool:
    return any(marker in normalised_sentence for marker in HISTORICAL_MARKERS)
