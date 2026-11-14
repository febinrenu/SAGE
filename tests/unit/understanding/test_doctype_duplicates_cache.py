"""Document typing, near-duplicate clustering and the content cache."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from pydantic import BaseModel

from sage.application.ports import LLMRequest
from sage.application.understanding.doctype import (
    classify_document,
    classify_structurally,
    structural_features,
)
from sage.application.understanding.duplicates import (
    cluster_duplicates,
    title_tokens,
    titles_overlap,
)
from sage.application.understanding.llm_cache import CachedStructuredGenerator
from sage.domain.documents import DocType, ParsedDocument
from sage.domain.errors import ProviderBadResponse
from sage.infrastructure.cache.content_cache import FileContentCache
from sage.infrastructure.parsing.registry import default_parser


def parse(doc_id: str, text: str) -> ParsedDocument:
    return default_parser().parse(doc_id, text.encode("utf-8"))


def label_of(doc: ParsedDocument, *, internal: bool = False) -> tuple[DocType, float]:
    label, confidence, _ = classify_structurally(structural_features(doc, internal_marker=internal))
    return label, confidence


def test_structure_decides_the_confident_kinds() -> None:
    article = parse("a.md", "# T\n\n_Section: S_ · _Last updated: 2026-01-01_\n\n- x\n")
    assert label_of(article) == (DocType.REFERENCE_ARTICLE, 0.9)
    log = parse("c.md", "# L\n\n## 2026-01-01\nA.\n\n## 2025-01-01\nB.\n\n## 2024-01-01\nC.\n")
    assert label_of(log)[0] is DocType.CHANGELOG
    thread = parse("t.txt", "Q\n==\n\n[a · 2024-01-02]\nhi\n")
    assert label_of(thread)[0] is DocType.FORUM_THREAD
    table = parse("t.csv", "a,b\n1,2\n3,4\n")
    assert label_of(table)[0] is DocType.DATA_TABLE
    assert label_of(article, internal=True)[0] is DocType.INTERNAL_NOTE


def test_undated_article_is_a_lower_confidence_reference_article() -> None:
    doc = parse("u.md", "# Old guide\n\n- Something.\n")
    assert label_of(doc) == (DocType.REFERENCE_ARTICLE, 0.75)


def test_html_shapes_are_told_apart_by_their_bullets() -> None:
    region = parse(
        "r.html",
        "<html><body><h1>In Norway</h1><ul><li>Currency: NOK.</li><li>Tax rate: 25%.</li>"
        "<li>Methods: cards.</li></ul></body></html>",
    )
    assert label_of(region)[0] is DocType.REGIONAL_PAGE
    prices = parse(
        "p.html",
        "<html><body><h1>Pricing</h1><ul><li>Free: 0 per month</li><li>Team: 49 per month</li>"
        "</ul></body></html>",
    )
    assert label_of(prices)[0] is DocType.MARKETING_PAGE
    news = parse(
        "n.html",
        "<html><body><h1>News</h1><p>We are introducing new things.</p></body></html>",
    )
    assert label_of(news)[0] is DocType.ANNOUNCEMENT


class ScriptedLabeller:
    model_id = "fake/model"

    def __init__(self, label: str | None) -> None:
        self.label = label

    def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
        if self.label is None:
            raise ProviderBadResponse("garbage")
        return model_cls.model_validate({"label": self.label, "rationale": "scripted"})


AMBIGUOUS = "<html><body><h1>Odd page</h1><p>Short text here.</p></body></html>"


def classify(label: str | None, doc_text: str = AMBIGUOUS, doc_id: str = "o.html"):  # type: ignore[no-untyped-def]
    doc = parse(doc_id, doc_text)
    features = structural_features(doc, internal_marker=False)
    return classify_document(doc, features, doc.canonical_text, ScriptedLabeller(label))


def test_a_confident_structure_never_calls_the_model() -> None:
    doc = parse("t.csv", "a,b\n1,2\n")
    features = structural_features(doc, internal_marker=False)
    label, confidence, _, notes = classify_document(doc, features, "", ScriptedLabeller("other"))
    assert (label, confidence) == (DocType.DATA_TABLE, 0.95)
    assert "model_label" not in notes


def test_model_fills_in_when_structure_has_no_signal() -> None:
    label, confidence, _, notes = classify("announcement")
    assert label is DocType.ANNOUNCEMENT
    assert confidence == 0.6
    assert notes["structural_label"] == "other"


def test_agreement_raises_confidence() -> None:
    label, confidence, rationale, _ = classify(
        "announcement", "<html><body><h1>News</h1><p>We are introducing x.</p></body></html>"
    )
    assert (label, confidence) == (DocType.ANNOUNCEMENT, 0.95)
    assert "model agrees" in rationale


def test_disagreement_keeps_the_structural_label_and_lowers_confidence() -> None:
    doc = "<html><body><h1>News</h1><p>We are introducing x.</p></body></html>"
    label, confidence, rationale, notes = classify("marketing_page", doc)
    assert label is DocType.ANNOUNCEMENT
    assert confidence == 0.6
    assert notes["disagreement"] is True
    assert "marketing_page" in rationale


def test_model_failure_falls_back_to_structure_and_says_so() -> None:
    label, _, rationale, notes = classify(None)
    assert label is DocType.OTHER
    assert "model unavailable" in rationale
    assert notes["model_error"] == "ProviderBadResponse"


def test_no_generator_means_structure_only() -> None:
    doc = parse("o.html", AMBIGUOUS)
    features = structural_features(doc, internal_marker=False)
    assert classify_document(doc, features, "", None)[0] is DocType.OTHER


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("Customer Portal", "Customer Portal FAQ", True),
        ("Coupons", "Coupons guide", True),
        ("API keys", "How to roll API keys", True),
        ("Invoice attachments", "Invoice attachments (2024)", True),
        ("QuickBooks integration", "Xero integration", False),
        ("Python SDK", "Ruby SDK", False),
        ("Accepting payments in Norway", "Accepting payments in Sweden", False),
        ("", "Anything", False),
    ],
)
def test_title_overlap_separates_duplicates_from_templated_siblings(
    a: str, b: str, expected: bool
) -> None:
    assert titles_overlap(a, b) is expected


def test_title_tokens_are_lowercased_and_lightly_stemmed() -> None:
    assert title_tokens("API Keys!") == frozenset({"api", "key"})


def test_cluster_requires_both_similarity_and_title_overlap() -> None:
    ids = ["a", "b", "c", "d"]
    titles = {"a": "Coupons", "b": "Coupons guide", "c": "Python SDK", "d": "Ruby SDK"}
    same = np.array([1.0, 0.0], dtype=np.float32)
    vectors = np.stack([same, same, same, same])  # every pair is maximally similar
    clusters = cluster_duplicates(ids, titles, vectors, 0.85)
    assert clusters["a"] == clusters["b"] is not None
    assert clusters["c"] is None
    assert clusters["d"] is None


def test_cluster_threshold_and_stable_ids() -> None:
    ids = ["x", "y"]
    titles = {"x": "Portal", "y": "Portal FAQ"}
    far = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
    assert cluster_duplicates(ids, titles, far, 0.85) == {"x": None, "y": None}
    near = np.array([[1.0, 0.0], [1.0, 0.0]], dtype=np.float32)
    first = cluster_duplicates(ids, titles, near, 0.85)
    assert first == cluster_duplicates(list(reversed(ids)), titles, near, 0.85)
    assert first["x"].startswith("dup-")  # type: ignore[union-attr]


class CountingGenerator:
    model_id = "fake/model"

    def __init__(self) -> None:
        self.calls = 0

    def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
        self.calls += 1
        return model_cls.model_validate({"label": "other", "rationale": f"call {self.calls}"})


def _request(text: str = "hello") -> LLMRequest:
    from sage.application.ports import Message

    return LLMRequest(stage="doc_type", messages=(Message("user", text),))


def _label_model() -> type[BaseModel]:
    from sage.application.understanding.doctype import _Label

    return _Label


def test_cache_returns_the_stored_answer_without_a_second_call(tmp_path: Path) -> None:
    inner = CountingGenerator()
    cached = CachedStructuredGenerator(inner, FileContentCache(tmp_path), "v1")
    first = cached.generate(_request(), _label_model())
    second = cached.generate(_request(), _label_model())
    assert first == second
    assert (inner.calls, cached.misses, cached.hits) == (1, 1, 1)


def test_cache_key_covers_prompt_version_and_content(tmp_path: Path) -> None:
    inner = CountingGenerator()
    cache = FileContentCache(tmp_path)
    CachedStructuredGenerator(inner, cache, "v1").generate(_request("a"), _label_model())
    CachedStructuredGenerator(inner, cache, "v2").generate(_request("a"), _label_model())
    CachedStructuredGenerator(inner, cache, "v1").generate(_request("b"), _label_model())
    assert inner.calls == 3


def test_a_corrupt_cache_entry_is_recomputed(tmp_path: Path) -> None:
    inner = CountingGenerator()
    cache = FileContentCache(tmp_path)
    cached = CachedStructuredGenerator(inner, cache, "v1")
    cached.generate(_request(), _label_model())
    for entry in tmp_path.rglob("*.txt"):
        entry.write_text("not json", encoding="utf-8")
    cached.generate(_request(), _label_model())
    assert inner.calls == 2


def test_file_cache_round_trip_leaves_no_temp_files(tmp_path: Path) -> None:
    cache = FileContentCache(tmp_path)
    assert cache.get("ns", "k") is None
    cache.put("ns", "k", "value")
    cache.put("ns", "k", "newer")
    assert cache.get("ns", "k") == "newer"
    assert not list(tmp_path.rglob("*.tmp"))


def test_file_cache_sanitises_unsafe_names(tmp_path: Path) -> None:
    cache = FileContentCache(tmp_path)
    cache.put("a/b", "../../escape", "x")
    assert cache.get("a/b", "../../escape") == "x"
    assert all(tmp_path in p.parents for p in tmp_path.rglob("*.txt"))
