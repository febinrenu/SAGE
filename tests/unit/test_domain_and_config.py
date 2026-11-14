"""Behaviour that exists in the domain types and the configuration loader."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from sage.bootstrap.config import load_config
from sage.domain.documents import DateInfo, DateSource, ParsedDocument
from sage.domain.errors import NotReadyError, ProviderRateLimited
from sage.domain.reliability import ReliabilityScope, ReliabilityStat


def test_undated_documents_are_never_given_a_date() -> None:
    info = DateInfo()
    assert info.stated_date is None
    assert info.source is DateSource.NONE
    assert not info.is_dated


def test_dated_document_reports_dated() -> None:
    assert DateInfo(stated_date=date(2026, 1, 1), source=DateSource.HTML_META).is_dated


def test_whitespace_only_document_is_empty() -> None:
    doc = ParsedDocument(
        doc_id="x", title="", format="md", canonical_text="  \n", passages=(), content_hash="h"
    )
    assert doc.is_empty


def test_reliability_mean_and_prior_only() -> None:
    prior = ReliabilityStat(ReliabilityScope.DOCUMENT, "d", 1.0, 1.0, 0, 0.0)
    assert prior.mean == pytest.approx(0.5)
    assert prior.prior_only
    scored = ReliabilityStat(ReliabilityScope.DOC_TYPE, "t", 9.0, 1.0, 8, 0.1)
    assert scored.mean == pytest.approx(0.9)
    assert not scored.prior_only


def test_not_ready_error_keeps_reasons() -> None:
    err = NotReadyError(("a", "b"))
    assert err.reasons == ("a", "b")
    assert str(err) == "a; b"
    assert str(NotReadyError(())) == "not ready"


def test_rate_limited_carries_retry_after() -> None:
    assert ProviderRateLimited("slow down", retry_after=2.5).retry_after == 2.5


def test_committed_config_loads(repo_root: Path) -> None:
    config = load_config(repo_root / "config" / "sage.yaml")
    assert config.retrieval.rrf_k == 60
    assert 0.0 <= config.resolution.tau_margin <= 1.0


def test_unknown_config_keys_are_rejected(tmp_path: Path) -> None:
    text = (Path(__file__).resolve().parents[2] / "config" / "sage.yaml").read_text(
        encoding="utf-8"
    )
    bad = tmp_path / "sage.yaml"
    bad.write_text(text + "\nsurprise: 1\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        load_config(bad)
