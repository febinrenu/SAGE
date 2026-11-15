"use client";

import * as Collapsible from "@radix-ui/react-collapsible";
import { CaretDown, ChartScatter, MagnifyingGlassPlus } from "@phosphor-icons/react";
import Link from "next/link";
import { useState } from "react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge, Mono, StatusBadge } from "@/components/ui/badges";
import { buttonClass } from "@/components/ui/button";
import { Markdown } from "@/components/ui/markdown";
import { ErrorState, ScrollRegion, Skeleton, UnavailableMetric } from "@/components/ui/states";
import { MetricTile } from "@/components/viz/metrics";
import { useEvaluation, useReport } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { asConfig, asSummary, METRICS, type Metrics } from "@/lib/evaluation";
import { humanize, ms, percent, runLabel } from "@/lib/format";

type Scope = "overall" | "excluding_expected_to_fail" | "expected_to_fail_only";

const SCOPES: { key: Scope; label: string }[] = [
  { key: "overall", label: "All questions" },
  { key: "excluding_expected_to_fail", label: "Without expected failures" },
  { key: "expected_to_fail_only", label: "Expected failures only" },
];

function Breakdown({ title, groups }: { title: string; groups: Record<string, Metrics> | undefined }) {
  const entries = Object.entries(groups ?? {});
  if (entries.length === 0) return null;
  return (
    <div className="flex flex-col gap-3">
      <h3 className="text-body font-medium">{title}</h3>
      <ScrollRegion label={title}>
      <table className="w-full min-w-[420px] text-body-s">
        <thead>
          <tr className="text-left text-muted">
            <th className="py-1.5 font-normal">Group</th>
            <th className="py-1.5 font-normal">Rows</th>
            <th className="py-1.5 font-normal">Right outcome</th>
            <th className="py-1.5 font-normal">Correct</th>
          </tr>
        </thead>
        <tbody>
          {entries.map(([name, m]) => (
            <tr key={name} className="border-t border-line">
              <td className="py-2 pr-3">{humanize(name)}</td>
              <td className="py-2 pr-3 font-mono tabular">{m.rows ?? "–"}</td>
              {(["status_accuracy", "answer_correctness"] as const).map((k) => (
                <td key={k} className="py-2 pr-3">
                  <span className="flex items-center gap-2">
                    <span className="relative h-1.5 w-12 shrink-0 overflow-hidden rounded-pill bg-surface-sunken" aria-hidden>
                      <span className="absolute inset-y-0 left-0 rounded-pill bg-ink" style={{ width: `${(m[k] ?? 0) * 100}%` }} />
                    </span>
                    <span className="font-mono tabular">{percent(m[k])}</span>
                  </span>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      </ScrollRegion>
    </div>
  );
}

export function RunDetailView({ runId }: { runId: string }) {
  const run = useEvaluation(runId);
  const report = useReport(runId);
  const [scope, setScope] = useState<Scope>("overall");
  const [showExpected, setShowExpected] = useState(true);

  if (run.isPending) {
    return (
      <PageBody wide>
        <Skeleton className="h-10 w-1/3" />
        <Skeleton className="mt-8 h-72 w-full" />
      </PageBody>
    );
  }
  if (run.isError) {
    return (
      <PageBody>
        <ErrorState error={run.error} onRetry={() => run.refetch()} />
      </PageBody>
    );
  }

  const summary = asSummary(run.data.summary);
  const config = asConfig(run.data.config);
  const metrics = summary[scope] ?? {};
  const label = runLabel(runId);
  const failures = (summary.failures ?? []).filter((f) => showExpected || !f.expected_to_fail);

  return (
    <PageBody wide>
      <PageHeader
        title={`${label.profile ? `${label.profile} run` : "Run"}, ${label.when}`}
        description={config.note || undefined}
        meta={
          <>
            <Badge>{summary.questions} questions</Badge>
            <Badge>{summary.runs?.length ?? 1} runs each</Badge>
            {config.split && <Badge>split: {config.split}</Badge>}
            {(summary.models ?? []).map((m) => (
              <Badge key={m} tone="ink">
                {m}
              </Badge>
            ))}
            {config.response_cache === false && <Badge tone="aqua">no answer cache</Badge>}
            {config.git_sha && <Mono>code {config.git_sha.slice(0, 10)}</Mono>}
          </>
        }
        actions={
          <>
            <Link href={`/app/evaluation/${runId}/calibration`} className={buttonClass("ghost", "s")}>
              <ChartScatter size={14} /> Confidence
            </Link>
            <Link href={`/app/evaluation/${runId}/retrieval`} className={buttonClass("ghost", "s")}>
              <MagnifyingGlassPlus size={14} /> Retrieval
            </Link>
          </>
        }
      />

      <div className="mt-6 inline-flex rounded-pill border border-line-strong p-1" role="tablist" aria-label="Which questions to score">
        {SCOPES.map((s) => (
          <button
            key={s.key}
            type="button"
            role="tab"
            aria-selected={scope === s.key}
            onClick={() => setScope(s.key)}
            className={cn("rounded-pill px-4 py-1.5 text-body-s transition-colors", scope === s.key ? "bg-ink text-paper" : "text-muted hover:text-text")}
          >
            {s.label}
          </button>
        ))}
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-5">
        {METRICS.map((info) => {
          const value = metrics[info.key];
          return (
            <MetricTile
              key={info.key}
              label={info.label}
              definition={`${info.definition} ${info.higherIsBetter ? "Higher is better." : "Lower is better."}`}
              value={value === null || value === undefined ? <UnavailableMetric label="Not measured in this run" /> : percent(value)}
              tone={info.key === "status_accuracy" ? "lime" : "plain"}
            />
          );
        })}
      </div>
      <p className="mt-3 text-body-s text-muted">
        {metrics.rows ?? 0} scored rows, {metrics.errors ?? 0} failed calls.
      </p>

      <div className="mt-10 grid gap-10 lg:grid-cols-2 2xl:grid-cols-3">
        <Breakdown title="By level" groups={summary.by_level} />
        <Breakdown title="By split" groups={summary.by_split} />
        <Breakdown title="By model" groups={summary.by_model} />
      </div>

      <div className="mt-10 grid gap-10 lg:grid-cols-2">
        <Section title="Consistency" description="The same question asked again should get the same outcome and the same facts." className="mt-0">
          <div className="grid grid-cols-2 gap-3">
            <MetricTile label="Same outcome on every repeat" value={percent(summary.consistency?.same_status_rate)} tone="aqua" />
            <MetricTile label="Same facts on every repeat" value={percent(summary.consistency?.same_facts_rate)} />
          </div>
          <p className="mt-3 text-body-s text-muted">
            {summary.consistency?.items_with_multiple_runs ?? 0} questions were asked more than once.{" "}
            {(summary.consistency?.unstable_items ?? []).length
              ? `Unstable: ${(summary.consistency?.unstable_items ?? []).map(String).join(", ")}.`
              : "None changed between repeats."}
          </p>
        </Section>
        <Section title="Latency" description="Server time inside the API, and client time including transport." className="mt-0">
          <dl className="grid grid-cols-2 gap-3 text-body-s">
            {(
              [
                ["Server p50", summary.latency?.server_ms?.p50],
                ["Server p95", summary.latency?.server_ms?.p95],
                ["Client p50", summary.latency?.client_ms?.p50],
                ["Client p95", summary.latency?.client_ms?.p95],
              ] as const
            ).map(([name, value]) => (
              <div key={name} className="rounded-m border border-line p-3">
                <dt className="text-muted">{name}</dt>
                <dd className="mt-1 text-title-m tabular">{ms(value)}</dd>
              </div>
            ))}
          </dl>
          <ul className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1 text-body-s text-muted">
            {Object.entries(summary.latency?.stages_ms ?? {}).map(([stage, value]) => (
              <li key={stage} className="flex justify-between">
                <span>{humanize(stage)}</span>
                <span className="font-mono tabular">
                  {ms(value.p50)} / {ms(value.p95)}
                </span>
              </li>
            ))}
          </ul>
        </Section>
      </div>

      <Section
        title={`Failures (${failures.length})`}
        description="Every question that failed in at least one run. Expected failures say why we expected them."
        actions={
          <label className="flex items-center gap-2 text-body-s text-muted">
            <input type="checkbox" checked={showExpected} onChange={(e) => setShowExpected(e.target.checked)} className="accent-[var(--ink)]" />
            Include expected failures
          </label>
        }
      >
        {failures.length === 0 ? (
          <p className="text-body text-muted">No failures.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {failures.map((failure) => (
              <li key={failure.id}>
                <Link
                  href={`/app/evaluation/${runId}/questions/${encodeURIComponent(failure.id)}`}
                  className={cn(
                    "grid gap-2 rounded-m border px-4 py-3 transition-colors hover:border-line-strong md:grid-cols-[80px_minmax(0,1fr)_auto] md:items-center",
                    failure.expected_to_fail ? "border-dashed border-line-strong" : "border-line",
                  )}
                >
                  <Mono className="text-text">{failure.id}</Mono>
                  <span className="min-w-0">
                    <span className="block truncate text-body">{failure.question}</span>
                    <span className="block text-body-s text-muted">
                      {failure.expected_to_fail ? `Expected to fail: ${failure.fail_reason}` : null}
                      {!failure.expected_to_fail && failure.missing_fact_groups.length > 0 ? "A required fact was missing. " : null}
                      {!failure.expected_to_fail && failure.forbidden_violations.length > 0 ? "A forbidden value appeared. " : null}
                      {failure.leak_internal ? "Internal content appeared. " : null}
                      {failure.error ? `Error: ${failure.error}` : null}
                    </span>
                  </span>
                  <span className="flex flex-wrap items-center gap-1.5 md:justify-end">
                    <span className="text-body-s text-muted">expected</span>
                    {failure.expected_statuses.map((s) => (
                      <Badge key={s}>{s}</Badge>
                    ))}
                    <span className="text-body-s text-muted">got</span>
                    {[...new Set(failure.got_status)].map((s) => (
                      <StatusBadge key={s} status={s} />
                    ))}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Collapsible.Root className="mt-10 rounded-l border border-line">
        <Collapsible.Trigger className="flex w-full items-center justify-between px-5 py-4 text-left text-title-m">
          The written report
          <CaretDown size={16} />
        </Collapsible.Trigger>
        <Collapsible.Content className="border-t border-line px-5 py-4">
          {report.isPending && <Skeleton className="h-40 w-full" />}
          {report.isError && <ErrorState error={report.error} onRetry={() => report.refetch()} />}
          {report.data && (report.data.markdown ? <Markdown>{report.data.markdown}</Markdown> : <p className="text-muted">This run has no report.</p>)}
        </Collapsible.Content>
      </Collapsible.Root>
    </PageBody>
  );
}
