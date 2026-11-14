"""Near-duplicate document clusters.

Embedding similarity alone cannot separate a genuine duplicate (an FAQ restating a guide) from a
templated sibling (two country pages, two SDK pages): both score very high. A duplicate covers the
same subject, so its title words contain, or are contained in, the other title's words. Templated
siblings differ in the one word that names their own subject, so neither title contains the other.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence

import numpy as np
from numpy.typing import NDArray


def title_tokens(title: str) -> frozenset[str]:
    words = re.findall(r"[a-z0-9]+", title.lower())
    return frozenset(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words)


def titles_overlap(a: str, b: str) -> bool:
    """True when one title's words are all contained in the other's."""
    ta, tb = title_tokens(a), title_tokens(b)
    return bool(ta) and bool(tb) and (ta <= tb or tb <= ta)


def token_overlap_ratio(a: str, b: str) -> float:
    """Shared words as a fraction of all words in either name (Jaccard on stemmed tokens)."""
    ta, tb = title_tokens(a), title_tokens(b)
    union = ta | tb
    return len(ta & tb) / len(union) if union else 0.0


def cluster_duplicates(
    doc_ids: Sequence[str],
    titles: Mapping[str, str],
    vectors: NDArray[np.float32],
    threshold: float,
) -> dict[str, str | None]:
    """Map each document to a stable cluster id, or None when it has no near-duplicate."""
    parent = list(range(len(doc_ids)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    similarity = vectors @ vectors.T
    for i in range(len(doc_ids)):
        for j in range(i + 1, len(doc_ids)):
            if similarity[i, j] >= threshold and titles_overlap(
                titles[doc_ids[i]], titles[doc_ids[j]]
            ):
                parent[find(j)] = find(i)

    groups: dict[int, list[str]] = {}
    for index, doc_id in enumerate(doc_ids):
        groups.setdefault(find(index), []).append(doc_id)

    result: dict[str, str | None] = dict.fromkeys(doc_ids)
    for members in groups.values():
        if len(members) < 2:
            continue
        digest = hashlib.sha256("|".join(sorted(members)).encode("utf-8")).hexdigest()[:10]
        for doc_id in members:
            result[doc_id] = f"dup-{digest}"
    return result
