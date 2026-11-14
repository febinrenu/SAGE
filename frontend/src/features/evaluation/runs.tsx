"use client";

import { ArrowRight, ArrowsLeftRight } from "@phosphor-icons/react";
import Link from "next/link";

import { PageBody, PageHeader } from "@/components/shell/page";
import { Badge } from "@/components/ui/badges";
import { buttonClass } from "@/components/ui/button";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { useEvaluations } from "@/lib/api/queries";
import { asSummary } from "@/lib/evaluation";
import { ms, percent, runLabel } from "@/lib/format";

export function RunsView() {
  const evaluations = useEvaluations();
  const runs = [...(evaluations.data?.results ?? [])].sort((a, b) => b.run_id.localeCompare(a.run_id));

  return (
    <PageBody wide>
      <PageHeader
        title="Evaluation"
        description="Published runs of the evaluation harness: our own questions, each asked several times, scored for the right outcome, correct facts, citations, abstention, consistency and latency. Questions we expect to fail are included and reported."
        actions={
          runs.length > 1 ? (
            <Link href="/app/evaluation/compare" className={buttonClass("ghost", "s")}>
              <ArrowsLeftRight size={14} /> Compare two runs
            </Link>
          ) : undefined
        }
      />
      {evaluations.isPending && <Skeleton className="mt-8 h-64 w-full" />}
      {evaluations.isError && <ErrorState error={evaluations.error} onRetry={() => evaluations.refetch()} className="mt-8" />}
      {evaluations.isSuccess && runs.length === 0 && (
        <EmptyState title="No published runs" className="mt-8">
          Runs appear here once their results are committed under evaluation/results/.
        </EmptyState>
      )}
      {runs.length > 0 && (
        <ul className="mt-8 grid gap-4 lg:grid-cols-2">
          {runs.map((run, index) => {
            const summary = asSummary(run.summary);
            const overall = summary.overall ?? {};
            const label = runLabel(run.run_id);
            return (
              <li key={run.run_id}>
                <Link
                  href={`/app/evaluation/${run.run_id}`}
                  className="plate group flex h-full flex-col gap-5 rounded-l p-6 transition-transform duration-200 hover:-translate-y-0.5"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={index === 0 ? "accent" : "neutral"}>{index === 0 ? "latest" : label.when}</Badge>
                    <Badge tone="ink">{label.profile || "run"}</Badge>
                    <span className="text-body-s text-muted">
                      {summary.questions} questions x {summary.runs?.length ?? 1} runs
                    </span>
                    <ArrowRight size={16} className="ml-auto transition-transform group-hover:translate-x-1" />
                  </div>
                  <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                    {(
                      [
                        ["Right outcome", percent(overall.status_accuracy)],
                        ["Correct", percent(overall.answer_correctness)],
                        ["Over-refusal", percent(overall.over_refusal_rate)],
                        ["Same on repeat", percent(summary.consistency?.same_status_rate)],
                      ] as const
                    ).map(([name, value]) => (
                      <div key={name}>
                        <dt className="text-body-s text-muted">{name}</dt>
                        <dd className="mt-1 text-title-l tabular">{value}</dd>
                      </div>
                    ))}
                  </dl>
                  <p className="text-body-s text-muted">
                    Models: {(summary.models ?? []).join(", ") || "unknown"}. Server p50 {ms(summary.latency?.server_ms?.p50)}.{" "}
                    {summary.failures?.length ?? 0} failures listed.
                  </p>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </PageBody>
  );
}
