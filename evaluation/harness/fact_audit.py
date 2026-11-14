"""Audit the committed understanding snapshot against the gold labels.

For every document the gold set names as stale or in conflict, did the fact layer recognise
it as part of a conflict (its claims sit in a fact that was resolved, removed or left
unresolved rather than standing alone)? A document whose claims all sit in single-source or
consensus facts was not recognised: its old value was never compared with the current one.

This measures the source-judgement layer, not the model. It reads only the snapshot and the
gold files, so it runs without a database or an API key.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .gold import GoldItem

NOT_A_CONFLICT = frozenset({"single_source", "consensus", None})


def _doc_of(passage_id: str) -> str:
    return passage_id.rsplit("#", 1)[0]


def load_snapshot(path: Path) -> Mapping[str, Any]:
    data: Mapping[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def audit(snapshot: Mapping[str, Any], items: Sequence[GoldItem]) -> dict[str, Any]:
    status = {f["canonical_key"]: f["status"] for f in snapshot["fact_states"]}
    claim_count: dict[str, int] = defaultdict(int)
    statuses: dict[str, set[str | None]] = defaultdict(set)
    for claim in snapshot["claims"]:
        doc = _doc_of(claim["passage_id"])
        claim_count[doc] += 1
        statuses[doc].add(status.get(claim.get("canonical_key")))

    def recognised(doc: str) -> bool:
        return bool(statuses[doc] - NOT_A_CONFLICT)

    expected: dict[str, list[str]] = {}
    for item in items:
        docs = sorted({d for group in item.expected_conflicts for d in group})
        if docs:
            expected[item.id] = docs
    per_doc = {d for docs in expected.values() for d in docs}
    hit = {d for d in per_doc if recognised(d)}

    # A document whose content became change events (the changelog) is covered without claims.
    event_docs = {_doc_of(e["passage_id"]) for e in snapshot.get("events", [])}
    public_docs = [d["doc_id"] for d in snapshot["documents"] if d.get("audience") != "internal"]
    return {
        "documents_expected_in_conflict": len(per_doc),
        "documents_recognised": len(hit),
        "recognition_rate": len(hit) / len(per_doc) if per_doc else None,
        "unrecognised_documents": sorted(per_doc - hit),
        "unrecognised_by_question": {
            i: [d for d in docs if d not in hit]
            for i, docs in expected.items()
            if any(d not in hit for d in docs)
        },
        "zero_claim_documents": sorted(
            d for d in public_docs if claim_count[d] == 0 and d not in event_docs
        ),
        "unresolved_facts": sorted(
            f"{f['subject']} / {f['attribute']}"
            for f in snapshot["fact_states"]
            if f["status"] == "unresolved"
        ),
    }


def render(result: Mapping[str, Any]) -> str:
    rate = result["recognition_rate"]
    lines = [
        "# Fact-layer audit",
        "",
        "- Documents the gold set expects to be in conflict: "
        f"{result['documents_expected_in_conflict']}",
        f"- Recognised as part of a conflict: {result['documents_recognised']}"
        f" ({'n/a' if rate is None else f'{rate:.0%}'})",
        f"- Public documents with no extracted claims: {len(result['zero_claim_documents'])}",
        "",
        "## Not recognised, by question",
        "",
    ]
    lines += [f"- {q}: {', '.join(docs)}" for q, docs in result["unrecognised_by_question"].items()]
    lines += ["", "## Documents with no claims", ""]
    lines += [f"- {d}" for d in result["zero_claim_documents"]] or ["- none"]
    lines += ["", "## Unresolved facts (check each is a real disagreement)", ""]
    lines += [f"- {f}" for f in result["unresolved_facts"]] or ["- none"]
    lines.append("")
    return "\n".join(lines)
