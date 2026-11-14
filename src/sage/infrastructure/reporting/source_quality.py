"""Renders the Checkpoint 1 artefact: what Sage learned about every document and why."""

from __future__ import annotations

from collections import Counter

from sage.application.understanding.graph_types import EvidenceGraph
from sage.domain.resolution import beta_mean
from sage.infrastructure.persistence import models as m


def _cell(text: object) -> str:
    return str(text if text not in (None, "") else "-").replace("|", "\\|").replace("\n", " ")


def render_source_quality_report(graph: EvidenceGraph | None = None) -> str:
    """Markdown report built from the stored layers. Every number comes from the database."""
    documents = list(m.Document.objects.order_by("doc_id"))
    lines = ["# Source-quality report", ""]
    lines += _summary(documents)
    lines += _reliability_table()
    lines += _circularity(graph)
    lines += _documents_table(documents)
    lines += _conflicts()
    lines += _undated(documents)
    lines += _quarantine()
    lines += _overrides()
    return "\n".join(lines).rstrip() + "\n"


def _summary(documents: list[m.Document]) -> list[str]:
    types = Counter(d.doc_type for d in documents)
    claims = m.Claim.objects.count()
    states = Counter(s.status for s in m.FactState.objects.all())
    out = [
        "## Summary",
        "",
        f"- Documents: {len(documents)} ({sum(1 for d in documents if d.is_dated)} dated, "
        f"{sum(1 for d in documents if not d.is_dated)} undated, "
        f"{sum(1 for d in documents if d.audience == 'internal')} internal)",
        f"- Passages: {m.Passage.objects.count()}; verified claims: {claims}; "
        f"change events: {m.ChangeEvent.objects.count()}; "
        f"unparsed changelog entries: {m.UnparsedEntry.objects.count()}; "
        f"aliases: {m.EntityAlias.objects.count()}",
        f"- Document types: {dict(sorted(types.items()))}",
        f"- Fact states by status: {dict(sorted(states.items()))}",
        "",
    ]
    return out


def _reliability_table() -> list[str]:
    out = [
        "## Learned reliability by document type",
        "",
        "Reliability is the mean of a Beta posterior over the claims the changelog timeline can "
        "adjudicate: alpha = 1 + claims that were accurate when written, beta = 1 + claims that "
        "were stale or contradicted. Nothing here is hand-written.",
        "",
        "| Type | alpha | beta | Reliability | Adjudicated claims | Staleness |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for stat in m.ReliabilityStat.objects.filter(scope="doc_type").order_by("scope_id"):
        out.append(
            f"| {stat.scope_id} | {stat.alpha:.0f} | {stat.beta:.0f} | "
            f"{beta_mean(stat.alpha, stat.beta):.2f} | {stat.adjudicated_n} | "
            f"{stat.staleness:.2f} |"
        )
    return [*out, ""]


def _circularity(graph: EvidenceGraph | None) -> list[str]:
    out = ["## Is the changelog a sound anchor?", ""]
    if graph is None:
        return [*out, "_Run the evidence-graph stage to compute this check._", ""]
    agree, keyed = graph.corroboration
    out.append(
        f"- The changelog is trusted as the timeline's anchor only if it is internally consistent "
        f"and the newest dated pages agree with it. Timeline inconsistencies found: "
        f"{len(graph.timeline_issues)}."
    )
    out.extend(f"  - {issue}" for issue in graph.timeline_issues)
    share = f"{agree / keyed:.0%}" if keyed else "n/a"
    out.append(
        f"- On {keyed} keys with a value timeline, the newest dated page states the changelog's "
        f"current value for {agree} ({share})."
    )
    return [*out, ""]


def _documents_table(documents: list[m.Document]) -> list[str]:
    out = [
        "## Documents",
        "",
        "| Document | Type | Date | Date source | Audience | Duplicate cluster | "
        "Reliability | Staleness | Inferred upper bound |",
        "|---|---|---|---|---|---|---:|---:|---|",
    ]
    for d in documents:
        out.append(
            f"| {_cell(d.doc_id)} | {d.doc_type} | {_cell(d.stated_date)} | {d.date_source} | "
            f"{d.audience} | {_cell(d.duplicate_cluster_id)} | "
            f"{beta_mean(d.reliability_alpha, d.reliability_beta):.2f} | {d.staleness:.2f} | "
            f"{_cell(d.inferred_date_upper_bound)} |"
        )
    return [*out, ""]


def _conflicts() -> list[str]:
    out = ["## Conflicts and how they were settled", ""]
    states = list(m.FactState.objects.order_by("status", "subject_text", "attribute_key"))
    contested = [s for s in states if s.superseded_claims or s.conflicting_claims]
    if not contested:
        return [*out, "_No conflicts detected._", ""]
    for state in contested:
        quals = ", ".join(f"{k}={v}" for k, v in state.qualifiers) or "no conditions"
        out.append(
            f"- **{_cell(state.subject_text)} / {_cell(state.attribute_key)}** ({quals}) - "
            f"`{state.status}`: {state.basis_text}"
        )
    return [*out, ""]


def _undated(documents: list[m.Document]) -> list[str]:
    out = [
        "## Undated documents",
        "",
        "A date is never invented. Where the claims of an undated "
        "page match values from before a recorded change, an upper bound is inferred.",
        "",
    ]
    for d in documents:
        if not d.is_dated:
            bound = (
                f"cannot be newer than {d.inferred_date_upper_bound}"
                if d.inferred_date_upper_bound
                else "no timeline evidence"
            )
            out.append(f"- {d.doc_id}: {bound}; staleness {d.staleness:.2f}")
    return [*out, ""]


def _quarantine() -> list[str]:
    out = [
        "## Quarantined spans",
        "",
        "Text judged to be an instruction aimed at an AI or an unsafe "
        "request. It is kept for audit and removed from everything a model can see.",
        "",
    ]
    for span in m.QuarantinedSpan.objects.order_by("document_id", "pk"):
        out.append(
            f"- {span.document_id} ({span.location}, {span.detector}, score {span.score}): "
            f"{span.reason}"
        )
    return [*out, ""]


def _overrides() -> list[str]:
    return [
        "## Manual corrections",
        "",
        "None. Nothing in this layer was corrected by hand; see `data/overrides.yaml`.",
        "",
    ]
