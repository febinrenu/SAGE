"""Canonical keys: put claims about the same property on a comparable footing.

Free-text (subject, attribute) pairs are grouped in two steps. First, pairs whose embeddings are
close are pre-grouped. Second, a model confirms or splits each pre-group, because "similar text" is
not "same property". If the model cannot confirm a group (no model, an outage or an invalid
answer) the group is split into singletons: a missed link only hides a possible conflict, whereas
a wrong merge would invent one.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel

from sage.application.ports import Embedder, LLMRequest, Message, StructuredGenerator
from sage.domain.claims import Qualifiers
from sage.domain.errors import ProviderError

_STOP = frozenset({"the", "a", "an", "of", "for", "per", "to", "in", "on", "is", "are", "and"})
MAX_GROUP_FOR_MODEL = 8
NO_MODEL_FLOOR = 0.92  # without a model to confirm, only very close pairs are merged


def normalise_phrase(text: str) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())
    stems = [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in _STOP]
    return " ".join(stems)


class _Partition(BaseModel):
    groups: list[list[int]]


_PARTITION_PROMPT = (
    "Each numbered line is a (subject: attribute) pair from different documents, with examples "
    "of the values those documents state. Use the examples: two lines describe the same property "
    "when the same kind of thing is measured under the same conditions, even if the wording "
    "differs. Group the lines that name exactly the same measurable property of the same "
    "thing, so that two documents "
    "stating different values for them would be contradicting each other. Different properties "
    "that merely sound alike (for example a limit versus a fee, or a duration versus a price) "
    "must be in separate groups. Return groups as lists of line numbers; every number must "
    "appear exactly once."
)


@dataclass(frozen=True, slots=True)
class PairProfile:
    """What the claims behind a (subject, attribute) pair actually state."""

    kinds: frozenset[str]  # kinds of value stated (percent, duration, money, ...)
    sample: str  # a few "condition: value" examples, shown to the model
    dims: frozenset[str] = frozenset()  # condition dimensions the claims carry (plan, ...)
    stated: frozenset[tuple[str, str]] = frozenset()  # (condition, value) pairs the claims state
    witnessed: frozenset[tuple[str, str, str]] = frozenset()  # (document, condition, value)


@dataclass(frozen=True, slots=True)
class GroupInfo:
    group_id: str
    subject: str
    attribute: str


class Canonicalizer:
    def __init__(
        self,
        embedder: Embedder,
        generator: StructuredGenerator | None,
        threshold: float,
    ) -> None:
        self._embedder = embedder
        self._generator = generator
        self._threshold = threshold if generator else max(threshold, NO_MODEL_FLOOR)
        self.model_splits = 0
        self.fallback_splits = 0
        self._samples: dict[tuple[str, str], str] = {}

    def group_pairs(
        self,
        pairs: Sequence[tuple[str, str]],
        profiles: Mapping[tuple[str, str], PairProfile] | None = None,
    ) -> dict[tuple[str, str], GroupInfo]:
        """Map every distinct (subject, attribute) pair to its canonical group.

        `profiles` says what each pair's claims state. Two pairs that state different kinds of
        value (a duration and a percentage) are never candidates for the same property, and the
        examples are shown to the model so it can judge identity from what is actually claimed.
        """
        counts = Counter(pairs)
        by_norm: dict[tuple[str, str], list[tuple[str, str]]] = {}
        for pair in counts:
            by_norm.setdefault((normalise_phrase(pair[0]), normalise_phrase(pair[1])), []).append(
                pair
            )
        norms = sorted(by_norm)
        kinds: dict[tuple[str, str], frozenset[str]] = {}
        dims: dict[tuple[str, str], frozenset[str]] = {}
        stated: dict[tuple[str, str], frozenset[tuple[str, str]]] = {}
        must_link: list[tuple[tuple[str, str], tuple[str, str]]] = []
        self._samples = {}
        for norm in norms:
            found = [profiles[p] for p in by_norm[norm] if profiles and p in profiles]
            kinds[norm] = frozenset().union(*(f.kinds for f in found)) if found else frozenset()
            dims[norm] = frozenset().union(*(f.dims for f in found)) if found else frozenset()
            stated[norm] = frozenset().union(*(f.stated for f in found)) if found else frozenset()
            self._samples[norm] = found[0].sample if found else ""

        if len(norms) > 1:
            vectors = self._embedder.embed([f"{s}: {a}" for s, a in norms])
            similarity = vectors @ vectors.T
            for i, a in enumerate(norms):
                for j in range(i + 1, len(norms)):
                    b = norms[j]
                    if kinds[a] and kinds[b] and not (kinds[a] & kinds[b]):
                        similarity[i, j] = similarity[j, i] = 0.0
                    elif (
                        _is_certain(similarity[i, j], kinds[a], kinds[b], dims[a], dims[b])
                        or _agree_on_values(
                            similarity[i, j], kinds[a], kinds[b], stated[a], stated[b]
                        )
                        or _same_scope_and_wording(
                            similarity[i, j], kinds[a], kinds[b], stated[a], stated[b]
                        )
                    ):
                        must_link.append((a, b))
            limit = MAX_GROUP_FOR_MODEL if self._generator else len(norms)
            clusters = _capped_clusters(similarity, self._threshold, limit)
        else:
            clusters = [[0]]

        parts: list[list[tuple[str, str]]] = []
        for members in clusters:
            parts.extend(self._confirm([norms[i] for i in members]))
        parts = _join_must_links(parts, must_link)
        witnessed = {
            n: frozenset().union(
                *(profiles[p].witnessed for p in by_norm[n] if profiles and p in profiles)
            )
            for n in norms
        }
        parts = [piece for part in parts for piece in _split_self_contradicting(part, witnessed)]

        result: dict[tuple[str, str], GroupInfo] = {}
        for part in parts:
            pairs_in_part = [p for n in part for p in by_norm[n]]
            rep = max(pairs_in_part, key=lambda p: (counts[p], -len(p[0] + p[1]), p))
            digest = hashlib.sha256(
                f"{normalise_phrase(rep[0])}|{normalise_phrase(rep[1])}".encode()
            ).hexdigest()[:12]
            info = GroupInfo(digest, rep[0], rep[1])
            for pair in pairs_in_part:
                result[pair] = info
        return result

    def _confirm(self, norms: list[tuple[str, str]]) -> list[list[tuple[str, str]]]:
        if len(norms) == 1:
            return [norms]
        if self._generator is None or len(norms) > MAX_GROUP_FOR_MODEL:
            self.fallback_splits += 1
            return [[n] for n in norms]
        lines = []
        for i, (s, a) in enumerate(norms):
            example = self._samples.get((s, a), "")
            lines.append(f"{i}. {s}: {a}" + (f"   e.g. {example}" if example else ""))
        listing = "\n".join(lines)
        request = LLMRequest(
            stage="canonical_group",
            messages=(Message("system", _PARTITION_PROMPT), Message("user", listing)),
            max_tokens=600,
        )
        try:
            partition = self._generator.generate(request, _Partition)
        except ProviderError:
            self.fallback_splits += 1
            return [[n] for n in norms]
        # Keep every group the model gave validly. A malformed answer (an index twice or out of
        # range, or one left out) costs only the lines it mishandled, which become singletons.
        used: set[int] = set()
        groups: list[list[int]] = []
        for group in partition.groups:
            clean = [i for i in dict.fromkeys(group) if 0 <= i < len(norms) and i not in used]
            if clean:
                used.update(clean)
                groups.append(clean)
        leftover = [i for i in range(len(norms)) if i not in used]
        if leftover:
            self.fallback_splits += 1
        if not groups:
            return [[n] for n in norms]
        self.model_splits += 1
        return [[norms[i] for i in group] for group in [*groups, *([i] for i in leftover)]]


NUMERIC_KINDS = frozenset({"money", "percent", "duration", "number", "range"})
CERTAIN_SIMILARITY = 0.84
AGREEMENT_SIMILARITY = 0.70  # lower floor when the pages also state the same values
AGREEMENT_MIN_CONDITIONS = 2  # conditions under which two pairs must state an equal value
SAME_SCOPE_SIMILARITY = 0.92  # wording this close plus an identical set of conditions


def _is_certain(
    similarity: float,
    kinds_a: frozenset[str],
    kinds_b: frozenset[str],
    dims_a: frozenset[str],
    dims_b: frozenset[str],
) -> bool:
    """Evidence strong enough to merge without asking a model.

    Both pairs state the same numeric kind of value under the same condition dimensions and
    their wording is very close. Free-text values are excluded: sounding alike proves little.
    """
    return (
        similarity >= CERTAIN_SIMILARITY
        and bool(kinds_a)
        and kinds_a == kinds_b
        and kinds_a <= NUMERIC_KINDS
        and dims_a == dims_b
    )


def _agree_on_values(
    similarity: float,
    kinds_a: frozenset[str],
    kinds_b: frozenset[str],
    stated_a: frozenset[tuple[str, str]],
    stated_b: frozenset[tuple[str, str]],
) -> bool:
    """Two similarly worded pairs that state equal values under several conditions are one property.

    Wording alone cannot tell "first-response target" from "first response time" apart from
    "retention of payment records" versus "retention of test data". Stating the same value for
    each of two or more distinct conditions (say, per plan) can: unrelated properties rarely
    coincide that often. Unconditioned values and values with no digit are ignored, because
    they match too easily.
    """
    shared = {
        condition
        for condition, value in stated_a & stated_b
        if condition and any(ch.isdigit() for ch in value)
    }
    return (
        similarity >= AGREEMENT_SIMILARITY
        and bool(kinds_a)
        and kinds_a == kinds_b
        and len(shared) >= AGREEMENT_MIN_CONDITIONS
    )


def _same_scope_and_wording(
    similarity: float,
    kinds_a: frozenset[str],
    kinds_b: frozenset[str],
    stated_a: frozenset[tuple[str, str]],
    stated_b: frozenset[tuple[str, str]],
) -> bool:
    """Near-identical wording over the same, or a nested, set of conditions is one property.

    Pages that disagree cannot be linked by equal values, but a page listing a fee for each of
    Starter, Pro and Scale and another listing a similarly named fee for the same three plans are
    describing one thing, even if the older page omits a plan. Values must be quantities (they
    contain a digit) and at least two conditions must be shared, so one condition is never enough.
    """
    scope_a = {condition for condition, _ in stated_a if condition}
    scope_b = {condition for condition, _ in stated_b if condition}
    quantities = all(any(ch.isdigit() for ch in value) for _, value in (*stated_a, *stated_b))
    return (
        similarity >= SAME_SCOPE_SIMILARITY
        and bool(kinds_a)
        and kinds_a == kinds_b
        and (scope_a <= scope_b or scope_b <= scope_a)
        and len(scope_a & scope_b) >= AGREEMENT_MIN_CONDITIONS
        and quantities
    )


def _differ_within_a_document(
    a: frozenset[tuple[str, str, str]], b: frozenset[tuple[str, str, str]]
) -> bool:
    """One document states different values for the two under the same conditions.

    A page seldom contradicts itself, so two properties it states side by side with different
    values (say, how long two kinds of log are kept) are different properties.
    """
    values_a: dict[tuple[str, str], set[str]] = {}
    for document, condition, value in a:
        values_a.setdefault((document, condition), set()).add(value)
    values_b: dict[tuple[str, str], set[str]] = {}
    for document, condition, value in b:
        values_b.setdefault((document, condition), set()).add(value)
    return any(key in values_b and values_a[key].isdisjoint(values_b[key]) for key in values_a)


def _split_self_contradicting(
    part: list[tuple[str, str]],
    witnessed: Mapping[tuple[str, str], frozenset[tuple[str, str, str]]],
) -> list[list[tuple[str, str]]]:
    """Divide a merged group so no two members contradict each other within one document.

    Members are placed greedily in sorted order into the first piece they do not clash with, so
    the result is deterministic. Whatever merged the group (a model or a rule), this wins: a
    missed link only hides a possible conflict, while a wrong merge invents one.
    """
    pieces: list[list[tuple[str, str]]] = []
    for member in sorted(part):
        for piece in pieces:
            if not any(_differ_within_a_document(witnessed[member], witnessed[o]) for o in piece):
                piece.append(member)
                break
        else:
            pieces.append([member])
    return pieces


def _join_must_links(
    parts: list[list[tuple[str, str]]],
    links: list[tuple[tuple[str, str], tuple[str, str]]],
) -> list[list[tuple[str, str]]]:
    """Merge any parts that a must-link connects, whatever the model decided."""
    owner = {norm: index for index, part in enumerate(parts) for norm in part}
    parent = list(range(len(parts)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in links:
        parent[find(owner[b])] = find(owner[a])
    merged: dict[int, list[tuple[str, str]]] = {}
    for index, part in enumerate(parts):
        merged.setdefault(find(index), []).extend(part)
    return list(merged.values())


def _capped_clusters(
    similarity: NDArray[np.float32], threshold: float, limit: int
) -> list[list[int]]:
    """Cluster by descending similarity, never letting a cluster grow past `limit`.

    The most similar pairs merge first and a merge that would exceed the cap is refused, so
    every cluster is small enough for a model to judge and the best matches are never the ones
    sacrificed (raising a global threshold would separate good pairs along with bad ones).
    Ties break by index order, so the result is deterministic.
    """
    count = similarity.shape[0]
    rows, cols = np.where(np.triu(similarity >= threshold, k=1))
    order = np.argsort(-similarity[rows, cols], kind="stable")
    parent = list(range(count))
    size = [1] * count

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for k in order.tolist():
        a, b = find(int(rows[k])), find(int(cols[k]))
        if a != b and size[a] + size[b] <= limit:
            parent[b] = a
            size[a] += size[b]
    clusters: dict[int, list[int]] = {}
    for i in range(count):
        clusters.setdefault(find(i), []).append(i)
    return list(clusters.values())


def canonical_key(group_id: str, qualifiers: Qualifiers) -> str:
    """A key that is equal exactly when the property and its conditions are equal."""
    quals = "|".join(f"{k}={v.lower()}" for k, v in sorted(qualifiers))
    return hashlib.sha256(f"{group_id}#{quals}".encode()).hexdigest()[:16]
