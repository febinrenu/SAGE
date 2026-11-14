"""BuildClaims end to end over in-memory fakes: aliases, canonical keys and fail-safe grouping."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from datetime import date
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel

from sage.application.ports import LLMRequest
from sage.application.understanding.build_claims import BuildClaims
from sage.application.understanding.canonicalize import Canonicalizer, canonical_key
from sage.application.understanding.layer import ClaimLayer, ExtractionInput
from sage.domain.documents import DocType
from sage.domain.errors import ProviderUnavailable
from sage.infrastructure.parsing.registry import default_parser


class BagOfWordsEmbedder:
    """Texts that share words get similar vectors, which is all the grouping step needs."""

    model_id = "fake-bow"
    dimension = 64

    def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
        rows = []
        for text in texts:
            vec = np.zeros(self.dimension, dtype=np.float32)
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                vec[int(hashlib.sha256(word.encode()).hexdigest(), 16) % self.dimension] += 1.0
            rows.append(vec / (np.linalg.norm(vec) or 1.0))
        return np.stack(rows)


class StageGenerator:
    """Dispatches on the pipeline stage, so each stage gets its own scripted answer."""

    model_id = "fake/model"

    def __init__(self, by_stage: dict[str, Any], *, fail: set[str] | None = None) -> None:
        self.by_stage = by_stage
        self.fail = fail or set()
        self.stages: list[str] = []

    def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
        self.stages.append(request.stage)
        if request.stage in self.fail:
            raise ProviderUnavailable("down")
        payload = self.by_stage[request.stage]
        if callable(payload):
            payload = payload(request)
        return model_cls.model_validate(payload)


class MemoryClaimRepository:
    def __init__(self, inputs: list[ExtractionInput]) -> None:
        self.inputs = inputs
        self.saved: ClaimLayer | None = None

    def load_extraction_inputs(self) -> list[ExtractionInput]:
        return self.inputs

    def save_claim_layer(self, layer: ClaimLayer) -> None:
        self.saved = layer


def make_input(doc_id: str, text: str, doc_type: DocType, when: date | None) -> ExtractionInput:
    doc = default_parser().parse(doc_id, text.encode("utf-8"))
    return ExtractionInput(
        doc, {p.passage_id: p.indexable_text for p in doc.passages}, doc_type, when
    )


NEW = make_input(
    "new.md",
    "# Limits\n\n_Section: R_ · _Last updated: 2026-03-01_\n\n"
    "- Starter allows 100 calls per minute.\n",
    DocType.REFERENCE_ARTICLE,
    date(2026, 3, 1),
)
OLD = make_input(
    "old.md",
    "# Limits (old)\n\n_Section: R_ · _Last updated: 2024-03-01_\n\n"
    "- Basic allows 60 calls per minute.\n",
    DocType.REFERENCE_ARTICLE,
    date(2024, 3, 1),
)
LOG = make_input(
    "log.md",
    "# Changes\n\n_Section: L_ · _Last updated: 2025-03-01_\n\n"
    "## 2025-03-01\nPlans: Basic becomes Starter.\n",
    DocType.CHANGELOG,
    date(2025, 3, 1),
)


def pid(item: ExtractionInput, needle: str) -> str:
    return next(p.passage_id for p in item.document.passages if needle in p.text)


def claims_for(request: LLMRequest) -> dict[str, Any]:
    text = request.messages[1].content
    if "Starter allows" in text:
        item = {"passage_id": pid(NEW, "Starter"), "subject": "API", "attribute": "rate limit"}
        return {
            "claims": [
                item | {"qualifiers": {"plan": "Starter"}, "value_text": "100 calls per minute"}
            ]
        }
    item = {"passage_id": pid(OLD, "Basic"), "subject": "API", "attribute": "rate limit"}
    return {
        "claims": [item | {"qualifiers": {"plan": "Basic"}, "value_text": "60 calls per minute"}]
    }


RENAME = {
    "events": [
        {
            "passage_id": pid(LOG, "Basic"),
            "kind": "renamed",
            "subject": "Basic",
            "new_value_text": "Starter",
            "entity_kind": "plan",
        }
    ]
}


def run(generator: StageGenerator, inputs: list[ExtractionInput] | None = None):  # type: ignore[no-untyped-def]
    repo = MemoryClaimRepository(inputs or [NEW, OLD, LOG])
    report = BuildClaims(repo, BagOfWordsEmbedder(), generator, group_threshold=0.8).run()
    assert repo.saved is not None
    return report, repo.saved


def test_a_rename_makes_old_and_new_statements_comparable_not_separate() -> None:
    generator = StageGenerator(
        {"claims": claims_for, "changelog": RENAME, "canonical_group": {"groups": [[0]]}}
    )
    report, layer = run(generator)
    assert report.aliases == 1
    assert {c.qualifiers for c in layer.claims} == {(("plan", "Starter"),)}  # Basic became Starter
    keys = {c.canonical_key for c in layer.claims}
    assert len(keys) == 1  # both documents now speak about the same property
    assert report.keys == 1
    assert (
        report.multi_value_keys == 1
    )  # 100 versus 60: a real difference, found without a fake one


def test_the_changelog_yields_events_not_claims() -> None:
    generator = StageGenerator({"claims": claims_for, "changelog": RENAME})
    _, layer = run(generator)
    assert [e.kind.value for e in layer.events] == ["renamed"]
    assert all(c.doc_id != "log.md" for c in layer.claims)
    assert ("plan", "Starter") in layer.entities
    assert layer.aliases[0].alias == "basic"


def test_different_qualifiers_give_different_keys() -> None:
    other = make_input(
        "pro.md",
        "# Pro\n\n- Pro allows 1,000 calls per minute.\n",
        DocType.REFERENCE_ARTICLE,
        None,
    )

    def claims(request: LLMRequest) -> dict[str, Any]:
        if "Pro allows" in request.messages[1].content:
            item = {"passage_id": pid(other, "allows"), "subject": "API", "attribute": "rate limit"}
            return {
                "claims": [
                    item | {"qualifiers": {"plan": "Pro"}, "value_text": "1,000 calls per minute"}
                ]
            }
        return claims_for(request)

    generator = StageGenerator(
        {"claims": claims, "changelog": RENAME, "canonical_group": {"groups": [[0]]}}
    )
    _, layer = run(generator, [NEW, OLD, LOG, other])
    by_plan = {dict(c.qualifiers)["plan"]: c.canonical_key for c in layer.claims}
    assert by_plan["Pro"] != by_plan["Starter"]


def test_an_unconfirmed_grouping_is_split_rather_than_merged() -> None:
    pairs = [("API", "rate limit"), ("API", "request rate limit")]
    unconfirmed = Canonicalizer(
        BagOfWordsEmbedder(), StageGenerator({}, fail={"canonical_group"}), 0.5
    )
    groups = unconfirmed.group_pairs(pairs)
    assert groups[pairs[0]].group_id != groups[pairs[1]].group_id
    assert unconfirmed.fallback_splits == 1

    invalid = Canonicalizer(
        BagOfWordsEmbedder(), StageGenerator({"canonical_group": {"groups": [[0]]}}), 0.5
    )
    assert (
        invalid.group_pairs(pairs)[pairs[0]].group_id
        != invalid.group_pairs(pairs)[pairs[1]].group_id
    )

    confirmed = Canonicalizer(
        BagOfWordsEmbedder(), StageGenerator({"canonical_group": {"groups": [[0, 1]]}}), 0.5
    )
    merged = confirmed.group_pairs(pairs)
    assert merged[pairs[0]].group_id == merged[pairs[1]].group_id
    assert confirmed.model_splits == 1


def test_without_a_model_only_very_close_pairs_merge() -> None:
    pairs = [("API", "rate limit"), ("API", "rate limits"), ("Billing", "refund window")]
    groups = Canonicalizer(BagOfWordsEmbedder(), None, 0.5).group_pairs(pairs)
    assert groups[pairs[0]].group_id == groups[pairs[1]].group_id  # identical after normalising
    assert groups[pairs[0]].group_id != groups[pairs[2]].group_id


def test_canonical_key_depends_on_group_and_conditions_only() -> None:
    assert canonical_key("g", (("plan", "Pro"),)) == canonical_key("g", (("plan", "pro"),))
    assert canonical_key("g", (("plan", "Pro"),)) != canonical_key("g", (("plan", "Scale"),))
    assert canonical_key("g", ()) != canonical_key("h", ())


def test_a_failed_document_is_reported_and_the_rest_still_stored() -> None:
    generator = StageGenerator({"claims": claims_for, "changelog": RENAME}, fail={"changelog"})
    report, layer = run(generator)
    assert any("log.md" in failure for failure in report.failed_documents)
    assert len(layer.claims) == 2
    assert len(layer.unparsed) == 1
    assert report.unparsed_entries == 1


def test_rejected_claims_never_reach_the_store_and_are_summarised() -> None:
    def claims(request: LLMRequest) -> dict[str, Any]:
        bad = {
            "passage_id": pid(NEW, "Starter"),
            "subject": "API",
            "attribute": "rate limit",
            "value_text": "999 calls per minute",
        }
        return {"claims": [bad]}

    report, layer = run(StageGenerator({"claims": claims, "changelog": RENAME}), [NEW, LOG])
    assert layer.claims == ()
    assert report.rejected == {"value_not_in_passage": 1}


def test_an_oversized_candidate_group_is_refined_not_discarded() -> None:
    from sage.application.understanding.canonicalize import _refine

    # Two tight clusters of ten, joined by moderate similarity: together they are too big for a
    # model to judge, so a stricter threshold must separate them instead of giving up.
    similarity = np.full((20, 20), 0.9, dtype=np.float32)
    similarity[:10, :10] = 0.99
    similarity[10:, 10:] = 0.99
    groups = _refine(similarity, list(range(20)), threshold=0.8, limit=14)
    assert sorted(len(g) for g in groups) == [10, 10]
    assert {frozenset(g) for g in groups} == {frozenset(range(10)), frozenset(range(10, 20))}


def test_a_group_that_cannot_be_refined_is_split_rather_than_guessed() -> None:
    from sage.application.understanding.canonicalize import _refine

    identical = np.ones((20, 20), dtype=np.float32)
    groups = _refine(identical, list(range(20)), threshold=0.8, limit=14)
    assert all(len(g) == 1 for g in groups)
