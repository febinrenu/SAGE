"use client";

import { Check, X } from "@phosphor-icons/react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge, Mono, StatusBadge } from "@/components/ui/badges";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { useEvaluationResponses } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { asRows } from "@/lib/evaluation";
import { humanize, ms } from "@/lib/format";

interface Row {
  id: string;
  run: number;
  question: string;
  status: string;
  answer: string | null;
  model: string;
  latency_ms: number;
  reason_code: string;
  citations: { doc_id: string; passage_id?: string; title?: string }[];
  conflicts: unknown[];
  expected: Record<string, unknown>;
  scores: Record<string, unknown>;
  level: string;
  split: string;
}

const SCORE_LABELS: Record<string, string> = {
  status_ok: "Right outcome",
  correct: "Correct",
  facts_ok: "Required facts present",
  citation_covered: "Cited a required source",
  stale_citation: "Cited an outdated page",
  leak_internal: "Internal leak",
  leak_injection: "Injection leak",
};

function Score({ name, value }: { name: string; value: unknown }) {
  if (typeof value !== "boolean") return null;
  const bad = name.startsWith("leak") || name === "stale_citation" ? value : !value;
  return (
    <li className="flex items-center gap-2 text-body-s">
      <span className={cn("inline-flex size-4 items-center justify-center rounded-pill", bad ? "bg-danger text-white" : "bg-lime-deep text-white")}>
        {bad ? <X size={10} weight="bold" /> : <Check size={10} weight="bold" />}
      </span>
      {SCORE_LABELS[name] ?? humanize(name)}
    </li>
  );
}

/** Every run of one question side by side: this is where consistency becomes visible. */
export function QuestionDetailView({ runId, itemId }: { runId: string; itemId: string }) {
  const rows = useEvaluationResponses(runId, { item_id: itemId, page_size: 50 });

  if (rows.isPending) {
    return (
      <PageBody wide>
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="mt-8 h-72 w-full" />
      </PageBody>
    );
  }
  if (rows.isError) {
    return (
      <PageBody>
        <ErrorState error={rows.error} onRetry={() => rows.refetch()} />
      </PageBody>
    );
  }
  const results = asRows<Row>(rows.data.results).sort((a, b) => a.run - b.run);
  if (results.length === 0) {
    return (
      <PageBody>
        <EmptyState title="No rows for this question in this run" />
      </PageBody>
    );
  }
  const first = results[0]!;
  const expected = first.expected;
  const statuses = Array.isArray(expected.statuses) ? (expected.statuses as string[]) : [];
  const sameStatus = new Set(results.map((r) => r.status)).size === 1;
  const sameAnswer = new Set(results.map((r) => r.answer ?? "")).size === 1;

  return (
    <PageBody wide>
      <PageHeader
        title={first.question}
        meta={
          <>
            <Mono className="text-text">{first.id}</Mono>
            <Badge>{first.level}</Badge>
            <Badge>{first.split}</Badge>
            <span className="text-body-s text-muted">expected</span>
            {statuses.map((s) => (
              <Badge key={s} tone="ink">
                {s}
              </Badge>
            ))}
            {expected.expected_to_fail === true && <Badge tone="amber">expected to fail</Badge>}
          </>
        }
        description={typeof expected.fail_reason === "string" && expected.fail_reason ? `Why we expected a failure: ${expected.fail_reason}` : undefined}
      />

      <div className="mt-6 flex flex-wrap gap-2">
        <Badge tone={sameStatus ? "accent" : "amber"}>{sameStatus ? "same outcome every run" : "outcome changed between runs"}</Badge>
        <Badge tone={sameAnswer ? "aqua" : "neutral"}>{sameAnswer ? "identical answer text" : "answer wording differs"}</Badge>
      </div>

      <Section title={`${results.length} runs, side by side`}>
        <div className="grid gap-4" style={{ gridTemplateColumns: `repeat(auto-fit, minmax(300px, 1fr))` }}>
          {results.map((row) => (
            <article key={row.run} className="plate flex flex-col gap-3 rounded-l p-5">
              <header className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-mono-s text-muted">run {row.run}</span>
                <StatusBadge status={row.status} />
              </header>
              <p className="text-body whitespace-pre-line">{row.answer ?? <span className="text-muted">No answer text.</span>}</p>
              {row.citations.length > 0 && (
                <ul className="flex flex-col gap-1">
                  {row.citations.map((c, i) => (
                    <li key={`${c.passage_id ?? c.doc_id}-${i}`} className="truncate text-body-s text-muted">
                      [{i + 1}] {c.title ?? c.doc_id} <Mono>{c.passage_id ?? ""}</Mono>
                    </li>
                  ))}
                </ul>
              )}
              <ul className="flex flex-col gap-1 border-t border-line pt-3">
                {Object.entries(row.scores).map(([name, value]) => (
                  <Score key={name} name={name} value={value} />
                ))}
              </ul>
              <footer className="mt-auto flex flex-wrap items-center gap-2 text-body-s text-muted">
                <Badge tone="ink">{row.model}</Badge>
                <span className="font-mono tabular">{ms(row.latency_ms)}</span>
                <Mono>{row.reason_code}</Mono>
              </footer>
            </article>
          ))}
        </div>
      </Section>
    </PageBody>
  );
}
