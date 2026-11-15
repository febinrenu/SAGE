"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMemo } from "react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge, Mono, StatusBadge } from "@/components/ui/badges";
import { EmptyState, ErrorState, ScrollRegion, Skeleton } from "@/components/ui/states";
import { useEvaluationResponses, useEvaluations } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { asRows, asSummary, METRICS } from "@/lib/evaluation";
import { percent, runLabel } from "@/lib/format";

interface Row {
  id: string;
  run: number;
  question: string;
  status: string;
  scores: { correct?: boolean };
}

/** All rows of a run (two pages of at most 200 cover every published run). */
function useAllRows(run: string | undefined) {
  const first = useEvaluationResponses(run ?? "", { page: 1, page_size: 200 }, Boolean(run));
  const more = (first.data?.count ?? 0) > 200;
  const second = useEvaluationResponses(run ?? "", { page: 2, page_size: 200 }, Boolean(run) && more);
  const rows = [...asRows<Row>(first.data?.results), ...asRows<Row>(second.data?.results)];
  return { rows, pending: first.isPending || (more && second.isPending), error: first.error ?? second.error };
}

function perQuestion(rows: Row[]): Map<string, { question: string; statuses: string[]; correct: number; runs: number }> {
  const map = new Map<string, { question: string; statuses: string[]; correct: number; runs: number }>();
  for (const row of rows) {
    const entry = map.get(row.id) ?? { question: row.question, statuses: [], correct: 0, runs: 0 };
    entry.statuses.push(row.status);
    entry.correct += row.scores.correct ? 1 : 0;
    entry.runs += 1;
    map.set(row.id, entry);
  }
  return map;
}

export function CompareView() {
  const evaluations = useEvaluations();
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const runs = useMemo(() => [...(evaluations.data?.results ?? [])].sort((a, b) => b.run_id.localeCompare(a.run_id)), [evaluations.data]);
  const left = params.get("a") ?? runs.find((r) => r.run_id.endsWith("extractive"))?.run_id ?? runs[1]?.run_id;
  const right = params.get("b") ?? runs.find((r) => r.run_id !== left)?.run_id;
  const a = useAllRows(left);
  const b = useAllRows(right);

  function choose(name: "a" | "b", value: string) {
    const next = new URLSearchParams(params.toString());
    next.set(name, value);
    router.replace(`${pathname}?${next}`, { scroll: false });
  }

  if (evaluations.isPending) return <PageBody><Skeleton className="h-72 w-full" /></PageBody>;
  if (evaluations.isError) return <PageBody><ErrorState error={evaluations.error} /></PageBody>;
  if (runs.length < 2) {
    return (
      <PageBody>
        <EmptyState title="Two published runs are needed to compare" />
      </PageBody>
    );
  }

  const summaryA = asSummary(runs.find((r) => r.run_id === left)?.summary).overall ?? {};
  const summaryB = asSummary(runs.find((r) => r.run_id === right)?.summary).overall ?? {};
  const qa = perQuestion(a.rows);
  const qb = perQuestion(b.rows);
  const changed = [...qa.entries()]
    .filter(([id, x]) => {
      const y = qb.get(id);
      if (!y) return false;
      const sx = [...new Set(x.statuses)].sort().join();
      const sy = [...new Set(y.statuses)].sort().join();
      return sx !== sy || x.correct / x.runs !== y.correct / y.runs;
    })
    .map(([id, x]) => ({ id, x, y: qb.get(id)! }));

  const picker = (name: "a" | "b", value: string | undefined) => (
    <label className="flex flex-col gap-1 text-body-s text-muted">
      {name === "a" ? "Run A" : "Run B"}
      <select value={value} onChange={(e) => choose(name, e.target.value)} className="h-10 rounded-pill border border-line-strong bg-surface-raised px-3 text-body text-text">
        {runs.map((r) => {
          const l = runLabel(r.run_id);
          return (
            <option key={r.run_id} value={r.run_id}>
              {l.profile} {l.when}
            </option>
          );
        })}
      </select>
    </label>
  );

  return (
    <PageBody wide>
      <PageHeader
        title="Compare two runs"
        description="Typically the deterministic extractive profile against the hosted model: the decisions should match, and the difference should show up in how well answers are worded and covered."
      />
      <div className="mt-6 flex flex-wrap gap-4">
        {picker("a", left)}
        {picker("b", right)}
      </div>

      <Section title="Metrics">
        <ScrollRegion label="Questions whose outcome changed" className="rounded-l border border-line">
          <table className="w-full min-w-[620px] text-body-s">
            <thead className="text-left text-muted">
              <tr>
                <th className="border-b border-line px-4 py-3 font-normal">Metric</th>
                <th className="border-b border-line px-4 py-3 font-normal">A</th>
                <th className="border-b border-line px-4 py-3 font-normal">B</th>
                <th className="border-b border-line px-4 py-3 font-normal">B minus A</th>
              </tr>
            </thead>
            <tbody>
              {METRICS.map((m) => {
                const va = summaryA[m.key];
                const vb = summaryB[m.key];
                const delta = typeof va === "number" && typeof vb === "number" ? vb - va : null;
                const better = delta !== null && delta !== 0 && (delta > 0) === m.higherIsBetter;
                return (
                  <tr key={m.key} className="border-b border-line last:border-b-0">
                    <td className="px-4 py-2.5">{m.label}</td>
                    <td className="px-4 py-2.5 font-mono tabular">{percent(va)}</td>
                    <td className="px-4 py-2.5 font-mono tabular">{percent(vb)}</td>
                    <td className={cn("px-4 py-2.5 font-mono tabular", delta === null || delta === 0 ? "text-muted" : better ? "text-lime-deep" : "text-danger")}>
                      {delta === null ? "–" : `${delta > 0 ? "+" : ""}${(delta * 100).toFixed(1)} pts`}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </ScrollRegion>
      </Section>

      <Section title={`Questions that differ (${changed.length})`} description="Outcome or correctness changed between the two runs.">
        {(a.pending || b.pending) && <Skeleton className="h-40 w-full" />}
        {a.error || b.error ? <ErrorState error={a.error ?? b.error} /> : null}
        {!a.pending && !b.pending && changed.length === 0 && <p className="text-body text-muted">Every question behaved the same.</p>}
        <ul className="flex flex-col gap-2">
          {changed.map(({ id, x, y }) => (
            <li key={id} className="grid gap-2 rounded-m border border-line px-4 py-3 md:grid-cols-[80px_minmax(0,1fr)_auto_auto] md:items-center">
              <Link href={`/app/evaluation/${right}/questions/${encodeURIComponent(id)}`}>
                <Mono className="text-text underline-offset-4 hover:underline">{id}</Mono>
              </Link>
              <span className="truncate text-body-s">{x.question}</span>
              <span className="flex items-center gap-1.5">
                <span className="text-body-s text-muted">A</span>
                {[...new Set(x.statuses)].map((s) => (
                  <StatusBadge key={s} status={s} />
                ))}
                <Badge>{x.correct}/{x.runs}</Badge>
              </span>
              <span className="flex items-center gap-1.5">
                <span className="text-body-s text-muted">B</span>
                {[...new Set(y.statuses)].map((s) => (
                  <StatusBadge key={s} status={s} />
                ))}
                <Badge>{y.correct}/{y.runs}</Badge>
              </span>
            </li>
          ))}
        </ul>
      </Section>
    </PageBody>
  );
}
