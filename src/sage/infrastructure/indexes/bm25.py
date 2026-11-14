"""In-process Okapi BM25 over the public passage text.

Written by hand: the corpus is a few thousand short passages, so a dependency
buys nothing and an explicit implementation keeps scoring and tie-breaking
fully deterministic.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence

from sage.application.ports import IndexedText, ScoredId

_TOKEN = re.compile(r"[a-z0-9]+(?:[._/-][a-z0-9]+)*")

# Common English function words carry no topic and, in natural-language questions, would
# otherwise match every passage. They are a property of the language, not of any corpus.
# "us" and "it" are deliberately absent: they are also the country codes US and IT, and
# negations such as "not" and "no" change meaning, so they are kept too.
STOP_WORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "can",
        "could",
        "do",
        "does",
        "did",
        "for",
        "from",
        "had",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "so",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    ]
)


def _singular(token: str) -> str:
    """Conservative plural folding for plain words; identifiers and numbers are untouched."""
    if len(token) <= 3 or not token.isalpha():
        return token
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens with plural folding and common stop words removed.

    Compound tokens such as ``v1/charges`` or ``4242`` are kept whole *and* split
    into their parts, so both an exact identifier and a plain word can match.
    """
    tokens: list[str] = []
    for match in _TOKEN.findall(text.lower()):
        if match in STOP_WORDS:
            continue
        tokens.append(_singular(match))
        parts = re.split(r"[._/-]", match)
        if len(parts) > 1:
            tokens.extend(_singular(p) for p in parts if p and p not in STOP_WORDS)
    return tokens


class Bm25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._ids: list[str] = []
        self._lengths: list[int] = []
        self._avg_len = 0.0
        self._postings: dict[str, list[tuple[int, int]]] = {}
        self._idf: dict[str, float] = {}

    def build(self, items: Sequence[IndexedText]) -> None:
        self._ids = [item.item_id for item in items]
        self._postings = {}
        self._lengths = []
        for position, item in enumerate(items):
            tokens = tokenize(item.text)
            self._lengths.append(len(tokens))
            for term, freq in Counter(tokens).items():
                self._postings.setdefault(term, []).append((position, freq))
        total = len(items)
        self._avg_len = sum(self._lengths) / total if total else 0.0
        self._idf = {
            term: math.log(1 + (total - len(posts) + 0.5) / (len(posts) + 0.5))
            for term, posts in self._postings.items()
        }

    def search(self, query: str, k: int) -> list[ScoredId]:
        scores: dict[int, float] = {}
        for term in set(tokenize(query)):
            posts = self._postings.get(term)
            if not posts:
                continue
            idf = self._idf[term]
            for position, freq in posts:
                norm = 1 - self.b + self.b * self._lengths[position] / (self._avg_len or 1.0)
                scores[position] = scores.get(position, 0.0) + idf * freq * (self.k1 + 1) / (
                    freq + self.k1 * norm
                )
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], self._ids[kv[0]]))
        return [ScoredId(self._ids[pos], score) for pos, score in ranked[: max(k, 0)]]
