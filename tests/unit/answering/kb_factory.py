"""Builds a small synthetic Knowledge for the answering tests (an invented product).

The claim and event helpers from the graph tests name passages `<doc>#p001` and `<log>#p<event>`,
so the passages below line up with them without any fix-up.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sage.application.answering.knowledge import (
    Knowledge,
    KnowledgeData,
    KnowledgePassage,
    build_knowledge,
)
from sage.application.understanding.graph_types import GraphInputs
from sage.domain.changes import ChangeEvent
from sage.domain.claims import Claim
from sage.domain.documents import DocType
from tests.unit.understanding.test_build_graph import claim, docs, event

REF, FORUM, LOG = DocType.REFERENCE_ARTICLE, DocType.FORUM_THREAD, DocType.CHANGELOG


def passage(
    pid: str, doc: str, text: str, kind: DocType = REF, stale: float = 0.0
) -> KnowledgePassage:
    return KnowledgePassage(
        passage_id=pid,
        doc_id=doc,
        title=doc,
        doc_type=kind,
        doc_date=date(2026, 1, 1),
        text=text,
        indexable_text=text,
        heading_path=(),
        reliability=0.8,
        staleness=stale,
    )


def make_kb(
    claims: list[Claim],
    events: list[ChangeEvent],
    passages: list[KnowledgePassage],
    info: dict[str, Any],
    *,
    internal: frozenset[str] = frozenset(),
    common: frozenset[str] = frozenset(),
) -> Knowledge:
    data = KnowledgeData(tuple(passages), (), internal, common)
    return build_knowledge(
        GraphInputs(tuple(claims), tuple(events), info),
        data,
        tau_margin=0.25,
        half_life_days=365,
    )


# A stand-in for the embedder's English vocabulary: words ordinary prose uses, corpus or not.
COMMON = frozenset(
    {
        "ignore", "combine", "include", "german", "weather", "docs", "doc", "stacked", "since",
        "plan", "plans", "customer", "asks", "ask", "same", "old", "current",
    }
)  # fmt: skip


def standard_kb(*, internal: frozenset[str] = frozenset()) -> Knowledge:
    """Zephyr widgets: a limit that changed, a per-plan fee, and an unsettled disagreement."""
    claims = [
        claim("c-new", "limits.md", "40", "2026-03-01", group="g-lim", subject="widgets",
              attribute="limit per team"),
        claim("c-old", "old.md", "25", "2024-06-01", group="g-lim", subject="widgets",
              attribute="limit per team"),
        claim("c-pro", "fees.md", "2%", "2026-02-01", group="g-fee", quals=(("plan", "Pro"),),
              subject="card", attribute="fee"),
        claim("c-scale", "fees.md", "1%", "2026-02-01", group="g-fee",
              quals=(("plan", "Scale"),), subject="card", attribute="fee"),
        claim("c-a", "retry-a.md", "8 retries", "2025-05-12", group="g-ret", subject="webhook",
              attribute="retries"),
        claim("c-b", "retry-b.md", "5 retries", "2025-05-19", group="g-ret", subject="webhook",
              attribute="retries"),
    ]  # fmt: skip
    events = [
        event("e1", "2026-02-01", "25", "40", group="g-lim", subject="widgets",
              attribute="limit per team", doc="log.md"),
    ]  # fmt: skip
    passages = [
        passage("limits.md#p001", "limits.md", "Each team may hold 40 widgets."),
        passage("old.md#p001", "old.md", "Each team may hold 25 widgets.", stale=1.0),
        passage("log.md#pe1", "log.md", "Widgets: the limit per team rises from 25 to 40.", LOG),
        passage("fees.md#p001", "fees.md", "Card fee on Pro: 2% per payment. Scale pays 1%."),
        passage("retry-a.md#p001", "retry-a.md", "Webhooks are retried 8 retries over a day."),
        passage("retry-b.md#p001", "retry-b.md", "Webhooks are retried 5 retries over half a day."),
        passage("guide.md#p001", "guide.md", "To archive a widget open it and choose Archive."),
    ]
    info = docs(
        ("limits.md", REF, "2026-03-01", None), ("old.md", REF, "2024-06-01", None),
        ("fees.md", REF, "2026-02-01", None), ("retry-a.md", REF, "2025-05-12", None),
        ("retry-b.md", REF, "2025-05-19", None), ("guide.md", REF, "2026-01-01", None),
        ("log.md", LOG, "2026-02-01", None),
    )  # fmt: skip
    return make_kb(claims, events, passages, info, internal=internal, common=COMMON)
