"""Rebuild the claim layer from a committed snapshot, with no model and no key.

The snapshot stores what the (cached, verified) model calls produced. Everything judged from it,
the relations, fact states and reliability, is recomputed deterministically by the graph stage,
and the recomputed fact-state statuses are compared with the snapshot as a reproducibility check.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from sage.application.understanding.layer import CanonicalGroup, ClaimLayer
from sage.domain.changes import ChangeEvent, ChangeKind, EntityAlias, UnparsedEntry
from sage.domain.claims import Claim, EnumerationClaim, ExtractionMethod, Polarity
from sage.domain.errors import SageError
from sage.domain.normalize import value_from_dict

SUPPORTED_VERSION = 1


class SnapshotError(SageError):
    """The snapshot cannot be loaded (wrong version, or it does not match the ingested corpus)."""


def _date(raw: str | None) -> date | None:
    return date.fromisoformat(raw) if raw else None


def _pairs(raw: Sequence[Sequence[str]]) -> tuple[tuple[str, str], ...]:
    return tuple((str(k), str(v)) for k, v in raw)


def claim_layer_from_snapshot(data: Mapping[str, Any]) -> ClaimLayer:
    if data.get("version") != SUPPORTED_VERSION:
        raise SnapshotError(f"unsupported snapshot version: {data.get('version')!r}")

    claims = tuple(
        Claim(
            claim_id=str(index),
            passage_id=c["passage_id"],
            doc_id=c["passage_id"].rsplit("#", 1)[0],
            subject=c["subject"],
            attribute=c["attribute"],
            qualifiers=_pairs(c["qualifiers"]),
            value_text=c["value_text"],
            value=value_from_dict(c["value"]),
            polarity=Polarity(c["polarity"]),
            asserted_at=_date(c["asserted_at"]),
            extraction_method=ExtractionMethod(c["extraction_method"]),
            extraction_confidence=float(c["extraction_confidence"]),
            canonical_key=c["canonical_key"],
            group_id=c["group_id"],
        )
        for index, c in enumerate(data["claims"])
    )
    events = tuple(
        ChangeEvent(
            event_id=str(index),
            passage_id=e["passage_id"],
            doc_id=e["passage_id"].rsplit("#", 1)[0],
            effective_date=date.fromisoformat(e["effective_date"]),
            kind=ChangeKind(e["kind"]),
            subject=e["subject"],
            attribute=e["attribute"],
            scope=_pairs(e["scope"]),
            old_value=value_from_dict(e["old_value"]) if e["old_value"] else None,
            new_value=value_from_dict(e["new_value"]) if e["new_value"] else None,
            old_value_text=e["old_value_text"],
            new_value_text=e["new_value_text"],
            sunset_date=_date(e["sunset_date"]),
            canonical_key=e["canonical_key"],
            group_id=e["group_id"],
        )
        for index, e in enumerate(data["events"])
    )
    aliases = tuple(
        EntityAlias(a["alias"], a["entity"], date.fromisoformat(a["valid_from"]), "")
        for a in data["aliases"]
    )
    enumerations = tuple(
        EnumerationClaim(e["passage_id"], e["kind"], tuple(e["members"]), bool(e["closed"]))
        for e in data["enumerations"]
    )
    unparsed = tuple(
        UnparsedEntry(u["passage_id"], _date(u["entry_date"]), u["reason"])
        for u in data.get("unparsed", [])
    )

    found: Counter[tuple[str, str]] = Counter()
    groups: dict[str, CanonicalGroup] = {}
    for claim in claims:
        found[("subject", claim.subject)] += 1
        found.update((dimension, value) for dimension, value in claim.qualifiers)
        if claim.canonical_key and claim.group_id:
            groups.setdefault(
                claim.canonical_key, CanonicalGroup(claim.group_id, claim.subject, claim.attribute)
            )
    for event in events:
        found[("subject", event.subject)] += 1
        found.update((dimension, value) for dimension, value in event.scope)
        if event.canonical_key and event.group_id:
            groups.setdefault(
                event.canonical_key,
                CanonicalGroup(event.group_id, event.subject, event.attribute or ""),
            )
    for alias in aliases:
        found[("entity", alias.entity)] += 1

    return ClaimLayer(
        claims=claims,
        events=events,
        unparsed=unparsed,
        enumerations=enumerations,
        aliases=aliases,
        entities=tuple(sorted(found)),
        groups=groups,
    )


def document_types(data: Mapping[str, Any]) -> dict[str, tuple[str, float, str]]:
    """doc_id -> (type, confidence, rationale) as the committed snapshot recorded them."""
    return {
        d["doc_id"]: (d["doc_type"], float(d["doc_type_confidence"]), d["doc_type_rationale"])
        for d in data["documents"]
    }


def status_mismatches(
    data: Mapping[str, Any], recomputed: Mapping[str, str]
) -> list[tuple[str, str, str]]:
    """(key, snapshot status, recomputed status) for every fact state that differs."""
    expected = {f["canonical_key"]: f["status"] for f in data["fact_states"]}
    return [
        (key, status, recomputed.get(key, "missing"))
        for key, status in sorted(expected.items())
        if recomputed.get(key) != status
    ]
