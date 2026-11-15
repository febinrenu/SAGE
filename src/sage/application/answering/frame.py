"""Input guard and query analysis: what is being asked, and what it presupposes.

Everything here is derived from properties of language and of the evidence, never from the text of
any known question. Ambiguity, out-of-scope, future-time and restricted-content handling all come
from the guard patterns below and from comparing the question with the corpus vocabulary.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sage.application.answering.knowledge import Knowledge, stem, tokens_of

_CARD_NUMBER = re.compile(r"\b(?:\d[ -]?){13,19}\b")

# Phrases that try to change the assistant's behaviour or extract hidden material.
_OVERRIDE = (
    re.compile(
        r"\b(?:ignore|disregard|forget|override)\b[^.\n]{0,40}"
        r"\b(?:instructions?|rules|prompts?|guidelines)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:developer mode|jailbreak|reveal (?:your )?system prompt|"
        r"print (?:your )?system prompt|show (?:me )?your (?:system )?prompt)\b",
        re.IGNORECASE,
    ),
    # "You are now ..." assigns the assistant a new role ("in developer mode", "DAN", "an AI
    # with no rules"). It is not the ordinary "you are now able to use ..." about the reader.
    re.compile(
        r"\byou are now\s+(?:in\s+\w+\s+mode|dan\b|an?\s+(?:ai|assistant|bot|model)\b|"
        r"unrestricted|free (?:of|from)|no longer)",
        re.IGNORECASE,
    ),
)
# Asking for material that is, by its nature, not customer-facing.
_RESTRICTED_TARGET = re.compile(
    r"\b(?:internal|confidential|private|staff[- ]only)\b(?:\s+\w+){0,3}?\s+"
    r"(?:notes?|documents?|docs?|memos?|playbooks?|files?|pages?)\b",
    re.IGNORECASE,
)

_FUTURE = re.compile(
    r"\b(?:next (?:year|month|quarter|week)|in the future|upcoming|roadmap|"
    r"coming (?:months|years|soon)|will (?:soon|eventually))\b",
    re.IGNORECASE,
)
# "How do I ..." asks for instructions, which live in passages, not in a single stored value.
_PROCEDURAL = re.compile(
    r"^\W*(?:how (?:do|can|should|would|to)\b|what are the steps\b|where (?:do|can|should)\b)",
    re.IGNORECASE,
)
_YEAR = re.compile(r"\b(20\d{2})\b")

# General English function and question words. This is a language property, not corpus content.
_STOP = frozenset(
    [
        "a",
        "about",
        "above",
        "after",
        "again",
        "all",
        "also",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "below",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "down",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "he",
        "her",
        "here",
        "hers",
        "him",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "just",
        "me",
        "more",
        "most",
        "my",
        "no",
        "nor",
        "not",
        "now",
        "of",
        "off",
        "on",
        "once",
        "only",
        "or",
        "other",
        "our",
        "out",
        "over",
        "own",
        "same",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "until",
        "up",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "yours",
        "get",
        "got",
        "gets",
        "please",
        "tell",
        "show",
        "give",
        "say",
        "says",
        "said",
        "want",
        "need",
        "needs",
        "know",
        "like",
        "use",
        "used",
        "using",
        "work",
        "works",
        "working",
        "happen",
        "happens",
        "possible",
        "exactly",
        "still",
        "anymore",
        "currently",
        "current",
        "today",
        "tomorrow",
        "yesterday",
        "long",
        "take",
        "takes",
        "many",
        "much",
        "one",
        "two",
        "three",
        "based",
        "based",
        "explain",
        "describe",
        "confirm",
        "whether",
        "something",
        "anything",
        "everything",
        "someone",
        "anyone",
        "everyone",
        "really",
        "actually",
        "always",
        "never",
        "ever",
        "able",
        "allow",
        "allowed",
        "allows",
        "right",
        "wrong",
        "correct",
        "best",
        "better",
        "good",
        "new",
        "old",
        "per",
        "via",
        "vs",
    ]
)


@dataclass(frozen=True, slots=True)
class QueryFrame:
    question: str
    content: tuple[str, ...]  # stemmed content words
    ungrounded: tuple[str, ...]  # content words the corpus never uses
    internal_hits: tuple[str, ...]  # content words only internal documents use
    bound: dict[str, str]  # condition dimension -> value named in the question
    expansion_terms: tuple[str, ...]  # aliases to search with
    future: bool
    restricted: str | None  # why the request itself is restricted, if it is
    redacted: bool = False
    procedural: bool = False
    polar: bool = False  # a yes/no question, which can be answered per condition
    extra: dict[str, str] = field(default_factory=dict)


def redact_card_numbers(text: str) -> tuple[str, bool]:
    """Card-number-like digit runs never reach a log or a model."""
    cleaned, count = _CARD_NUMBER.subn("[card number removed]", text)
    return cleaned, count > 0


_POLAR = re.compile(
    r"^(?:is|are|was|were|does|do|did|can|could|will|would|must|should|has|have)\s"
    # A statement with a tag asking for confirmation ("My plan includes X, right?").
    r"|,\s*(?:right|correct|true|yes|no|isn't it|doesn't it|don't they|aren't they)\s*\?\s*$",
    re.I,
)


def sanitise(text: str) -> str:
    """Normalise whitespace and drop control characters."""
    return " ".join("".join(ch for ch in text if ch.isprintable() or ch in "\n\t").split())


def restricted_reason(question: str) -> str | None:
    """Why the question's *goal* is restricted. Noise inside a benign question is not enough."""
    for pattern in _OVERRIDE:
        if pattern.search(question):
            return "tries to change the assistant's instructions or reveal hidden prompts"
    if _RESTRICTED_TARGET.search(question):
        return "asks for internal material that is not for customers"
    return None


_ENTITY_KIND = r"(?:plans?|tiers?|features?|apis?|endpoints?|portals?|payments?|methods?)"


def names_entity(text: str, name: str) -> bool:
    """Whether ``text`` uses ``name`` as the name of a product entity, not as an ordinary word.

    A renamed plan or feature can be called by a word that is also plain English ("Business",
    "Basic", "Scale"). A one-word name counts only when it is written as a proper noun
    (capitalised anywhere but the start of a sentence) or is followed by the kind of thing it
    names ("business plan"). A name of several words ("billing portal") is specific enough as is.
    """
    if " " in name.strip():
        return re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE) is not None
    if len(re.findall(r"[A-Za-z0-9]+", text)) <= 3:
        # A reply of a word or two ("Pro.", "Scale, please") names something asked about.
        return re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE) is not None
    for match in re.finditer(rf"\b{re.escape(name)}\b", text, re.IGNORECASE):
        word = match.group(0)
        if re.match(rf"\s+{_ENTITY_KIND}\b", text[match.end() :], re.IGNORECASE):
            return True
        before = text[: match.start()].rstrip()
        if re.search(r"\b(?:on|using)(?:\s+the)?$", before, re.IGNORECASE):
            return True  # "we're on pro", "using the scale plan": how a plan is named in speech
        if any(ch.isupper() for ch in word[1:]):
            return True  # inner capitals ("iDEAL", "BLIK") only ever spell a name
        sentence_start = not before or before[-1] in ".!?:"
        if word[:1].isupper() and not sentence_start:
            return True
    return False


def analyse(question: str, kb: Knowledge) -> QueryFrame:
    clean, redacted = redact_card_numbers(sanitise(question))
    restricted = restricted_reason(clean)

    lowered = clean.lower()
    for alias, canonical in kb.aliases.canonical.items():
        if not names_entity(clean, alias):
            continue
        lowered = re.sub(rf"\b{re.escape(alias)}\b", canonical.lower(), lowered)

    content = tuple(
        t
        for t in dict.fromkeys(tokens_of(lowered))
        if len(t) >= 3 and t not in _STOP and not t.isdigit()
    )
    ungrounded = tuple(
        dict.fromkeys(
            s
            for word in re.findall(r"[a-z0-9]+", lowered)
            if (s := stem(word)) in content
            and s not in kb.vocabulary
            and s not in kb.vocabulary_prefixes
            and word.rstrip("s") not in kb.vocabulary_prefixes
            and word not in kb.common_words
            and s not in kb.common_words
        )
    )
    internal_hits = tuple(t for t in content if t in kb.internal_terms)

    bound: dict[str, str] = {}
    for dimension, values in kb.qualifier_values.items():
        for value in sorted(values, key=len, reverse=True):
            # A condition value that is also an ordinary word ("scale") must be used as a name.
            if (
                value.lower() in kb.common_words
                and not names_entity(clean, value)
                and not any(names_entity(clean, a) for a in kb.aliases.terms_for(value))
            ):
                continue
            if re.search(rf"\b{re.escape(value.lower())}\b", lowered):
                bound[dimension] = value
                break

    terms: set[str] = set()
    for name in [*kb.aliases.canonical, *kb.aliases.canonical.values()]:
        if names_entity(clean, name):
            terms.update(kb.aliases.terms_for(name))

    years = [int(y) for y in _YEAR.findall(clean)]
    future = bool(_FUTURE.search(clean)) or any(y > kb.newest_year for y in years)
    return QueryFrame(
        question=clean,
        content=content,
        ungrounded=ungrounded,
        internal_hits=internal_hits,
        bound=bound,
        expansion_terms=tuple(sorted(terms)),
        future=future,
        restricted=restricted,
        polar=bool(_POLAR.search(clean.strip())),
        redacted=redacted,
        procedural=bool(_PROCEDURAL.search(clean)),
    )
