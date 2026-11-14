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
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel

from sage.application.ports import Embedder, LLMRequest, Message, StructuredGenerator
from sage.domain.claims import Qualifiers
from sage.domain.errors import ProviderError

_STOP = frozenset({"the", "a", "an", "of", "for", "per", "to", "in", "on", "is", "are", "and"})
MAX_GROUP_FOR_MODEL = 14
REFINE_STEP = 0.03
REFINE_CEILING = 0.99
NO_MODEL_FLOOR = 0.92  # without a model to confirm, only very close pairs are merged


def normalise_phrase(text: str) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())
    stems = [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in _STOP]
    return " ".join(stems)


class _Partition(BaseModel):
    groups: list[list[int]]


_PARTITION_PROMPT = (
    "Each numbered line is a (subject: attribute) pair from different documents. Group the lines "
    "that name exactly the same measurable property of the same thing, so that two documents "
    "stating different values for them would be contradicting each other. Different properties "
    "that merely sound alike (for example a limit versus a fee, or a duration versus a price) "
    "must be in separate groups. Return groups as lists of line numbers; every number must "
    "appear exactly once."
)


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

    def group_pairs(self, pairs: Sequence[tuple[str, str]]) -> dict[tuple[str, str], GroupInfo]:
        """Map every distinct (subject, attribute) pair to its canonical group."""
        counts = Counter(pairs)
        by_norm: dict[tuple[str, str], list[tuple[str, str]]] = {}
        for pair in counts:
            by_norm.setdefault((normalise_phrase(pair[0]), normalise_phrase(pair[1])), []).append(
                pair
            )
        norms = sorted(by_norm)

        if len(norms) > 1:
            vectors = self._embedder.embed([f"{s}: {a}" for s, a in norms])
            similarity = vectors @ vectors.T
            limit = MAX_GROUP_FOR_MODEL if self._generator else len(norms)
            clusters = _refine(similarity, list(range(len(norms))), self._threshold, limit)
        else:
            clusters = [[0]]

        result: dict[tuple[str, str], GroupInfo] = {}
        for members in clusters:
            for part in self._confirm([norms[i] for i in members]):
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
        listing = "\n".join(f"{i}. {s}: {a}" for i, (s, a) in enumerate(norms))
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
        flat = sorted(i for group in partition.groups for i in group)
        if flat != list(range(len(norms))):
            self.fallback_splits += 1
            return [[n] for n in norms]
        self.model_splits += 1
        return [[norms[i] for i in group] for group in partition.groups if group]


def _components(
    similarity: NDArray[np.float32], indices: list[int], threshold: float
) -> list[list[int]]:
    """Connected components of the 'similar enough' graph over the given indices."""
    parent = {i: i for i in indices}

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    grid = np.array(indices)
    sub = similarity[np.ix_(grid, grid)]
    rows, cols = np.where(np.triu(sub >= threshold, k=1))
    for r, c in zip(rows.tolist(), cols.tolist(), strict=True):
        parent[find(indices[c])] = find(indices[r])
    grouped: dict[int, list[int]] = {}
    for i in indices:
        grouped.setdefault(find(i), []).append(i)
    return list(grouped.values())


def _refine(
    similarity: NDArray[np.float32], indices: list[int], threshold: float, limit: int
) -> list[list[int]]:
    """Split components that are too large for a model to judge by raising the threshold."""
    result: list[list[int]] = []
    for component in _components(similarity, indices, threshold):
        if len(component) <= limit:
            result.append(component)
        elif threshold >= REFINE_CEILING:
            result.extend([i] for i in component)  # still too big at the ceiling: do not guess
        else:
            result.extend(_refine(similarity, component, threshold + REFINE_STEP, limit))
    return result


def canonical_key(group_id: str, qualifiers: Qualifiers) -> str:
    """A key that is equal exactly when the property and its conditions are equal."""
    quals = "|".join(f"{k}={v.lower()}" for k, v in sorted(qualifiers))
    return hashlib.sha256(f"{group_id}#{quals}".encode()).hexdigest()[:16]
