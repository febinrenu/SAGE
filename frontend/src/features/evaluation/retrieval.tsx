"use client";

import Link from "next/link";

import { PageBody, PageHeader } from "@/components/shell/page";
import { Badge, Mono } from "@/components/ui/badges";
import { EmptyState, ErrorState, ScrollRegion, Skeleton } from "@/components/ui/states";
import { useRetrieval } from "@/lib/api/queries";
import { humanize, ms, percent, runLabel } from "@/lib/format";

interface Summary {
  k?: number;
  questions?: number;
  questions_with_gold?: number;
  recall_at_k?: number | null;
  mean_source_coverage?: number | null;
  stale_and_current_both_retrieved?: number | null;
  mean_reciprocal_rank?: number | null;
  latency_ms?: { p50?: number | null; p95?: number | null };
  deterministic?: boolean;
  misses?: string[];
  missing_a_version?: string[];
}

function isSummary(value: unknown): value is Summary {
  return Boolean(value && typeof value === "object" && "recall_at_k" in (value as object));
}

export function RetrievalView({ runId }: { runId: string }) {
  const retrieval = useRetrieval(runId);
  const label = runLabel(runId);
  const data = retrieval.data?.retrieval;
  const ablations: [string, Summary][] =
    data && typeof data === "object"
      ? isSummary(data)
        ? [["full", data]]
        : Object.entries(data as Record<string, unknown>).filter((e): e is [string, Summary] => isSummary(e[1]))
      : [];

  return (
    <PageBody wide>
      <PageHeader
        title="Finding the right evidence"
        description="Retrieval measured on its own, before any answering: whether a required source is among the passages retrieved, and whether both the current and the outdated version of a fact are found (so the outdated one can be recognised). Each ablation removes one component."
        meta={<Link href={`/app/evaluation/${runId}`} className="text-body-s underline underline-offset-4">{`Back to the ${label.profile || ""} run, ${label.when}`}</Link>}
      />
      {retrieval.isPending && <Skeleton className="mt-8 h-72 w-full" />}
      {retrieval.isError && <ErrorState error={retrieval.error} onRetry={() => retrieval.refetch()} className="mt-8" />}
      {retrieval.isSuccess && ablations.length === 0 && (
        <EmptyState title="This run has no retrieval analysis" className="mt-8">
          Run the harness&apos;s retrieval command on this run to add one.
        </EmptyState>
      )}
      {ablations.length > 0 && (
        <ScrollRegion label="Retrieval recall by ablation" className="mt-8 rounded-l border border-line">
          <table className="w-full min-w-[820px] text-body-s">
            <thead className="text-left text-muted">
              <tr>
                {["Configuration", "Recall@k", "Source coverage", "Both versions found", "MRR", "Latency p50 / p95", "Deterministic"].map((h) => (
                  <th key={h} className="border-b border-line px-4 py-3 font-normal">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ablations.map(([name, s]) => (
                <tr key={name} className="border-b border-line last:border-b-0">
                  <td className="px-4 py-3 font-medium">
                    {humanize(name)} {s.k ? <span className="text-muted">(k={s.k})</span> : null}
                  </td>
                  <td className="px-4 py-3 font-mono tabular">{percent(s.recall_at_k)}</td>
                  <td className="px-4 py-3 font-mono tabular">{percent(s.mean_source_coverage)}</td>
                  <td className="px-4 py-3 font-mono tabular">{percent(s.stale_and_current_both_retrieved)}</td>
                  <td className="px-4 py-3 font-mono tabular">{s.mean_reciprocal_rank?.toFixed(3) ?? "–"}</td>
                  <td className="px-4 py-3 font-mono tabular">
                    {ms(s.latency_ms?.p50)} / {ms(s.latency_ms?.p95)}
                  </td>
                  <td className="px-4 py-3">{s.deterministic ? <Badge tone="accent">yes</Badge> : <Badge tone="amber">no</Badge>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {ablations[0]![1].misses && ablations[0]![1].misses.length > 0 && (
            <p className="border-t border-line px-4 py-3 text-body-s text-muted">
              Missed by the full configuration: {ablations[0]![1].misses.map((m) => <Mono key={m} className="mr-2 text-text">{m}</Mono>)}
            </p>
          )}
        </ScrollRegion>
      )}
    </PageBody>
  );
}
