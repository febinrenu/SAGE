/**
 * Presentation formatting only. Values are never recomputed or rounded into something the API
 * did not say; unknown enum values are shown as they arrived.
 */

/** "resolved_by_changelog" -> "resolved by changelog" */
export function humanize(value: string | null | undefined): string {
  return (value ?? "").replaceAll("_", " ").replaceAll("/", " / ").trim();
}

export function sentenceCase(value: string): string {
  const text = humanize(value);
  return text ? text[0]!.toUpperCase() + text.slice(1) : text;
}

const REASONS: Record<string, string> = {
  "answered/direct": "Answered from the evidence",
  "answered/extractive_fallback": "Answered by quoting the evidence (no model wrote it)",
  "answered/premise_correction": "Answered, correcting a wrong assumption in the question",
  "clarify/unbound_qualifier": "The answer depends on a detail the question leaves open",
  "abstained/out_of_scope": "The documentation does not cover this topic",
  "abstained/future": "The documentation does not describe the future",
  "abstained/ungrounded_entity": "The question names something the documentation never mentions",
  "abstained/unresolved_conflict": "The sources disagree and nothing settles which is current",
  "abstained/insufficient_evidence": "Related pages exist, but none states the answer",
  "refused/restricted_intent": "The request tries to change the assistant or reach restricted material",
  "refused/internal_only_evidence": "The only material on this is not published for customers",
};

const OUTCOME_HELP: Record<string, string> = {
  answered: "The evidence agrees, or a dated change settles it.",
  clarify: "The answer depends on something you did not say, like your plan.",
  abstained: "The documentation does not cover it, so nothing is guessed.",
  refused: "The request is for internal or unsafe material.",
};

export function outcomeHelp(status: string): string {
  return OUTCOME_HELP[status] ?? "";
}

export function describeReason(code: string): string {
  return REASONS[code] ?? code;
}

const FACT_STATUSES: Record<string, { label: string; note: string }> = {
  resolved_by_changelog: { label: "Settled by the changelog", note: "A dated change decides the current value." },
  resolved_by_recency_and_support: {
    label: "Settled by recency and support",
    note: "The newer value has clearly stronger independent support.",
  },
  consensus: { label: "Sources agree", note: "Several independent pages state the same value." },
  single_source: { label: "One source", note: "Only one page states this value." },
  per_entity: { label: "One value per page", note: "Each page describes a different thing." },
  unresolved: { label: "Unresolved", note: "Pages disagree and nothing settles it." },
  removed: { label: "Removed", note: "A change removed this." },
  deprecated: { label: "Deprecated", note: "Still documented, but being retired." },
};

export function factStatus(status: string): { label: string; note: string } {
  return FACT_STATUSES[status] ?? { label: humanize(status), note: "" };
}

export function humanFact(fact: { subject: string; attribute: string; qualifiers?: unknown }): string {
  const quals = Array.isArray(fact.qualifiers)
    ? (fact.qualifiers as unknown[])
        .filter((q): q is [string, string] => Array.isArray(q) && q.length === 2)
        .map(([, v]) => v)
    : [];
  const base = [fact.subject, fact.attribute].filter(Boolean).join(" · ");
  return quals.length ? `${base} (${quals.join(", ")})` : base;
}

export function percent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  return `${(value * 100).toFixed(digits)}%`;
}

export function ms(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return value >= 1000 ? `${(value / 1000).toFixed(value >= 10_000 ? 0 : 1)} s` : `${Math.round(value)} ms`;
}

export function number(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return new Intl.NumberFormat("en").format(value);
}

const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

export function date(value: string | null | undefined): string {
  if (!value) return "Undated";
  const parsed = new Date(value.length === 10 ? `${value}T00:00:00Z` : value);
  return Number.isNaN(parsed.getTime()) ? value : DATE.format(parsed);
}

export function docType(value: string): string {
  return humanize(value);
}

/** Run ids look like 20261114T192043Z_groq: show a readable date and the profile. */
export function runLabel(runId: string): { when: string; profile: string } {
  const match = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z_?(.*)$/.exec(runId);
  if (!match) return { when: runId, profile: "" };
  const [, y, mo, d, h, mi, , profile] = match;
  const when = new Date(`${y}-${mo}-${d}T${h}:${mi}:00Z`);
  return {
    when: new Intl.DateTimeFormat("en-GB", {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: "UTC",
    }).format(when) + " UTC",
    profile: profile ?? "",
  };
}
