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


def test_an_oversized_candidate_group_is_capped_with_its_best_matches_kept() -> None:
    from sage.application.understanding.canonicalize import _capped_clusters

    # Two tight clusters of ten joined by moderate similarity: together they are too big for a
    # model to judge, so the cap must refuse the merge that joins them.
    similarity = np.full((20, 20), 0.9, dtype=np.float32)
    similarity[:10, :10] = 0.99
    similarity[10:, 10:] = 0.99
    groups = _capped_clusters(similarity, threshold=0.8, limit=14)
    assert {frozenset(g) for g in groups} == {frozenset(range(10)), frozenset(range(10, 20))}


def test_a_good_pair_survives_inside_a_crowd_of_weaker_matches() -> None:
    from sage.application.understanding.canonicalize import _capped_clusters

    # Items 0 and 1 are close (0.86); everything else is similar at only 0.7. A global threshold
    # raised to fit the cap would split them; capped merging joins the best pair first.
    similarity = np.full((30, 30), 0.7, dtype=np.float32)
    similarity[0, 1] = similarity[1, 0] = 0.86
    groups = _capped_clusters(similarity, threshold=0.65, limit=14)
    assert max(len(g) for g in groups) <= 14
    assert next(g for g in groups if 0 in g).__contains__(1)


def test_clustering_is_deterministic_and_never_exceeds_the_cap() -> None:
    from sage.application.understanding.canonicalize import _capped_clusters

    identical = np.ones((20, 20), dtype=np.float32)
    first = _capped_clusters(identical, threshold=0.8, limit=14)
    assert first == _capped_clusters(identical, threshold=0.8, limit=14)
    assert max(len(g) for g in first) <= 14
    assert sorted(i for g in first for i in g) == list(range(20))


def test_repeated_or_out_of_range_indexes_are_ignored_but_the_valid_group_is_kept() -> None:
    pairs = [("API", "rate limit"), ("API", "request rate limit")]
    partition = {"groups": [[0, 1], [1, 7]]}  # index 1 repeated, 7 out of range
    canonicalizer = Canonicalizer(
        BagOfWordsEmbedder(), StageGenerator({"canonical_group": partition}), 0.1
    )
    groups = canonicalizer.group_pairs(pairs)
    assert groups[pairs[0]].group_id == groups[pairs[1]].group_id
    assert canonicalizer.model_splits == 1
    assert canonicalizer.fallback_splits == 0


def test_a_line_the_model_leaves_out_becomes_a_singleton_not_a_merge() -> None:
    pairs = [("API", "rate limit"), ("API", "request rate limit")]
    canonicalizer = Canonicalizer(
        BagOfWordsEmbedder(), StageGenerator({"canonical_group": {"groups": [[0]]}}), 0.1
    )
    groups = canonicalizer.group_pairs(pairs)
    assert groups[pairs[0]].group_id != groups[pairs[1]].group_id
    assert canonicalizer.fallback_splits == 1


class SameVectorEmbedder(BagOfWordsEmbedder):
    """Every text is maximally similar, so only the evidence rules decide."""

    def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
        return np.tile(np.ones(self.dimension, dtype=np.float32) / 8.0, (len(texts), 1))


def _split_everything(_: LLMRequest) -> dict[str, Any]:
    return {"groups": [[0], [1]]}  # a model that refuses to merge anything


def _profile(kind: str, dims: tuple[str, ...]):  # type: ignore[no-untyped-def]
    from sage.application.understanding.canonicalize import PairProfile

    return PairProfile(frozenset({kind}), "x", frozenset(dims))


def test_certain_numeric_pairs_merge_even_when_the_model_refuses() -> None:
    a, b = ("verification", "duration"), ("company document verification", "verification time")
    canonicalizer = Canonicalizer(
        SameVectorEmbedder(), StageGenerator({"canonical_group": _split_everything}), 0.65
    )
    groups = canonicalizer.group_pairs([a, b], {a: _profile("range", ()), b: _profile("range", ())})
    assert groups[a].group_id == groups[b].group_id


def test_the_model_keeps_the_final_say_on_free_text_values() -> None:
    a, b = ("error", "cause"), ("error", "fix")
    canonicalizer = Canonicalizer(
        SameVectorEmbedder(), StageGenerator({"canonical_group": _split_everything}), 0.65
    )
    groups = canonicalizer.group_pairs([a, b], {a: _profile("text", ()), b: _profile("text", ())})
    assert groups[a].group_id != groups[b].group_id


def test_pairs_under_different_conditions_are_not_merged_by_rule() -> None:
    a, b = ("fee", "monthly"), ("price", "monthly")
    canonicalizer = Canonicalizer(
        SameVectorEmbedder(), StageGenerator({"canonical_group": _split_everything}), 0.65
    )
    groups = canonicalizer.group_pairs(
        [a, b], {a: _profile("money", ("plan",)), b: _profile("money", ("country",))}
    )
    assert groups[a].group_id != groups[b].group_id


def test_different_kinds_of_value_never_become_candidates() -> None:
    a, b = ("limit", "size"), ("limit", "duration")
    generator = StageGenerator({"canonical_group": {"groups": [[0, 1]]}})
    canonicalizer = Canonicalizer(SameVectorEmbedder(), generator, 0.65)
    groups = canonicalizer.group_pairs(
        [a, b], {a: _profile("number", ()), b: _profile("duration", ())}
    )
    assert groups[a].group_id != groups[b].group_id
    assert generator.stages == []  # never even asked


class AngledEmbedder(BagOfWordsEmbedder):
    """Two texts at a fixed cosine similarity of 0.78: close, but below the 'certain' floor."""

    def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
        vectors = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for i in range(len(texts)):
            vectors[i, 0] = 1.0 if i == 0 else 0.78
            vectors[i, 1] = 0.0 if i == 0 else (1 - 0.78**2) ** 0.5
        return vectors


def _stated_profile(pairs: set[tuple[str, str]]):  # type: ignore[no-untyped-def]
    from sage.application.understanding.canonicalize import PairProfile

    return PairProfile(frozenset({"duration"}), "x", frozenset({"plan"}), frozenset(pairs))


def test_equal_values_under_several_conditions_merge_similarly_worded_pairs() -> None:
    a, b = ("support", "first response time"), ("first-response", "target")
    same = {("plan=pro", "24h"), ("plan=scale", "4h"), ("plan=starter", "48h")}
    canonicalizer = Canonicalizer(
        AngledEmbedder(), StageGenerator({"canonical_group": _split_everything}), 0.95
    )
    groups = canonicalizer.group_pairs(
        [a, b], {a: _stated_profile(same), b: _stated_profile(same | {("plan=pro", "24h")})}
    )
    assert groups[a].group_id == groups[b].group_id


def test_a_single_matching_condition_or_unconditioned_values_do_not_merge() -> None:
    a, b = ("test data", "retention period"), ("payment records", "retention period")
    one = {("plan=pro", "30d")}
    bare = {("", "30d"), ("", "7d")}
    for first, second in ((one, one), (bare, bare)):
        canonicalizer = Canonicalizer(
            AngledEmbedder(), StageGenerator({"canonical_group": _split_everything}), 0.95
        )
        groups = canonicalizer.group_pairs(
            [a, b], {a: _stated_profile(first), b: _stated_profile(second)}
        )
        assert groups[a].group_id != groups[b].group_id


def _witnessed_profile(items: set[tuple[str, str, str]]):  # type: ignore[no-untyped-def]
    from sage.application.understanding.canonicalize import PairProfile

    return PairProfile(frozenset({"duration"}), "x", frozenset(), frozenset(), frozenset(items))


def test_one_page_stating_different_values_keeps_two_properties_apart_even_if_a_model_merges() -> (
    None
):
    a, b = ("API request logs", "retention period"), ("Webhook delivery logs", "retention period")
    canonicalizer = Canonicalizer(
        SameVectorEmbedder(), StageGenerator({"canonical_group": {"groups": [[0, 1]]}}), 0.65
    )
    groups = canonicalizer.group_pairs(
        [a, b],
        {
            a: _witnessed_profile({("retention.md", "", "90d")}),
            b: _witnessed_profile({("retention.md", "", "30d")}),
        },
    )
    assert groups[a].group_id != groups[b].group_id


def test_different_pages_or_equal_values_do_not_keep_pairs_apart() -> None:
    a, b = ("API request logs", "retention period"), ("request logs", "retention period")
    canonicalizer = Canonicalizer(
        SameVectorEmbedder(), StageGenerator({"canonical_group": {"groups": [[0, 1]]}}), 0.65
    )
    groups = canonicalizer.group_pairs(
        [a, b],
        {
            a: _witnessed_profile({("one.md", "", "90d")}),
            b: _witnessed_profile({("two.md", "", "30d")}),  # another page: a real disagreement
        },
    )
    assert groups[a].group_id == groups[b].group_id
    same = {("one.md", "", "90d")}
    groups = canonicalizer.group_pairs(
        [a, b], {a: _witnessed_profile(same), b: _witnessed_profile(same)}
    )
    assert groups[a].group_id == groups[b].group_id


def test_composite_text_values_with_digits_also_count_as_agreement() -> None:
    from sage.application.understanding.canonicalize import PairProfile

    a, b = ("fee", "card payment fee"), ("card fee", "card fee")
    same = {("plan=pro", "1.9% + 0.20"), ("plan=scale", "1.5% + 0.15")}

    def profile(extra: set[tuple[str, str]]) -> PairProfile:
        return PairProfile(frozenset({"text"}), "x", frozenset({"plan"}), frozenset(same | extra))

    canonicalizer = Canonicalizer(
        AngledEmbedder(), StageGenerator({"canonical_group": _split_everything}), 0.95
    )
    groups = canonicalizer.group_pairs(
        [a, b], {a: profile({("plan=pro", "2.2% + 0.25")}), b: profile(set())}
    )
    assert groups[a].group_id == groups[b].group_id


def test_shared_values_without_digits_do_not_count_as_agreement() -> None:
    from sage.application.understanding.canonicalize import PairProfile

    a, b = ("sso", "included"), ("webhooks", "included")
    yes = frozenset({("plan=pro", "yes"), ("plan=scale", "yes")})
    profile = PairProfile(frozenset({"boolean"}), "x", frozenset({"plan"}), yes)
    canonicalizer = Canonicalizer(
        AngledEmbedder(), StageGenerator({"canonical_group": _split_everything}), 0.95
    )
    groups = canonicalizer.group_pairs([a, b], {a: profile, b: profile})
    assert groups[a].group_id != groups[b].group_id


def test_near_identical_wording_over_nested_conditions_merges_even_when_values_differ() -> None:
    from sage.application.understanding.canonicalize import PairProfile

    class Close(AngledEmbedder):
        def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
            vectors = np.zeros((len(texts), self.dimension), dtype=np.float32)
            for i in range(len(texts)):
                vectors[i, 0] = 1.0 if i == 0 else 0.95
                vectors[i, 1] = 0.0 if i == 0 else (1 - 0.95**2) ** 0.5
            return vectors

    a, b = ("fee", "card payment fee"), ("card fee", "card fee")

    def profile(pro: str, *, starter: bool) -> PairProfile:
        found = {("plan=pro", pro), ("plan=scale", "1.5%")} | (
            {("plan=starter", "2.4%")} if starter else set()
        )
        return PairProfile(frozenset({"text"}), "x", frozenset({"plan"}), frozenset(found))

    canonicalizer = Canonicalizer(
        Close(), StageGenerator({"canonical_group": _split_everything}), 0.99
    )
    older, current = profile("2.2%", starter=False), profile("1.9%", starter=True)
    groups = canonicalizer.group_pairs([a, b], {a: older, b: current})
    assert groups[a].group_id == groups[b].group_id


def test_one_shared_condition_or_a_different_scope_does_not_merge_by_wording() -> None:
    from sage.application.understanding.canonicalize import PairProfile

    class Close(AngledEmbedder):
        def embed(self, texts: Sequence[str]) -> NDArray[np.float32]:
            vectors = np.zeros((len(texts), self.dimension), dtype=np.float32)
            for i in range(len(texts)):
                vectors[i, 0] = 1.0 if i == 0 else 0.95
                vectors[i, 1] = 0.0 if i == 0 else (1 - 0.95**2) ** 0.5
            return vectors

    a, b = ("fee", "card payment fee"), ("card fee", "card fee")
    one = PairProfile(
        frozenset({"text"}), "x", frozenset({"plan"}), frozenset({("plan=pro", "1%")})
    )
    other = PairProfile(
        frozenset({"text"}),
        "x",
        frozenset({"plan"}),
        frozenset({("plan=starter", "1%"), ("plan=scale", "2%")}),
    )
    for first, second in ((one, one), (one, other)):
        canonicalizer = Canonicalizer(
            Close(), StageGenerator({"canonical_group": _split_everything}), 0.99
        )
        groups = canonicalizer.group_pairs([a, b], {a: first, b: second})
        assert groups[a].group_id != groups[b].group_id
