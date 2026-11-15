"use client";

import { ArrowRight } from "@phosphor-icons/react";
import Link from "next/link";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge } from "@/components/ui/badges";
import { buttonClass } from "@/components/ui/button";
import { ErrorState, Skeleton, UnavailableMetric } from "@/components/ui/states";
import { BarList, DayColumns, MetricTile, StackedBar } from "@/components/viz/metrics";
import { useActivity, useEvaluations, useModelStatus, useOverview } from "@/lib/api/queries";
import { asSummary, headlineRun, METRICS } from "@/lib/evaluation";
import { date, docType, factStatus, ms, number, percent, runLabel } from "@/lib/format";

function EvaluationHeadline() {
  const evaluations = useEvaluations();
  const status = useModelStatus();
  if (evaluations.isPending) return <Skeleton className="h-48 w-full" />;
  if (evaluations.isError) return <ErrorState error={evaluations.error} onRetry={() => evaluations.refetch()} />;
  const run = headlineRun(evaluations.data.results, status.data?.active_profiles.answer);
  if (!run) {
    return <p className="text-body text-muted">No evaluation run has been published yet.</p>;
  }
  const summary = asSummary(run.summary);
  const overall = summary.overall ?? {};
  const label = runLabel(run.run_id);
  const headline = ["status_accuracy", "answer_correctness", "over_refusal_rate", "internal_leak_rate"] as const;
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-2 text-body-s text-muted">
        <span>{label.when}</span>
        <Badge>{label.profile || "run"}</Badge>
        <span>
          {summary.questions ?? "?"} questions, {summary.runs?.length ?? "?"} runs each
        </span>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {headline.map((key) => {
          const info = METRICS.find((m) => m.key === key)!;
          const value = overall[key];
          return (
            <MetricTile
              key={key}
              label={info.label}
              definition={info.definition}
              value={value === null || value === undefined ? <UnavailableMetric /> : percent(value)}
              tone={key === "status_accuracy" ? "lime" : "plain"}
            />
          );
        })}
      </div>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-body-s text-muted">
        <span>
          Same outcome on every repeat: <strong className="text-text">{percent(summary.consistency?.same_status_rate)}</strong>
        </span>
        <span>
          Latency p50 / p95:{" "}
          <strong className="text-text">
            {ms(summary.latency?.server_ms?.p50)} / {ms(summary.latency?.server_ms?.p95)}
          </strong>
        </span>
        <span>
          Failures listed: <strong className="text-text">{summary.failures?.length ?? 0}</strong>
        </span>
      </div>
      <Link href={`/app/evaluation/${run.run_id}`} className={buttonClass("ghost", "s", "self-start")}>
        Open the run <ArrowRight size={14} />
      </Link>
    </div>
  );
}

function Activity() {
  const activity = useActivity(14);
  if (activity.isPending) return <Skeleton className="h-36 w-full" />;
  if (activity.isError) return <ErrorState error={activity.error} />;
  const data = activity.data;
  if (data.questions === 0) {
    return <p className="text-body text-muted">No questions have been asked through the API in the last 14 days.</p>;
  }
  const days = data.per_day.map((d) => ({ date: d.date, total: Object.values(d.by_status).reduce((a, b) => a + b, 0) }));
  return (
    <div className="flex flex-col gap-4">
      <DayColumns days={days} label={`Questions per day over the last ${data.days} days`} />
      <div className="flex flex-wrap gap-x-6 gap-y-1 text-body-s text-muted">
        <span>
          {number(data.questions)} questions
        </span>
        <span>
          p50 {ms(data.latency_ms.p50)}, p95 {ms(data.latency_ms.p95)}
        </span>
        <span>Answered without a model: {percent(data.fallback_rate)}</span>
      </div>
    </div>
  );
}

export function OverviewView() {
  const overview = useOverview();

  if (overview.isPending) {
    return (
      <PageBody wide>
        <Skeleton className="h-10 w-1/3" />
        <div className="mt-8 grid gap-3 md:grid-cols-4">
          {Array.from({ length: 8 }, (_, i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
      </PageBody>
    );
  }
  if (overview.isError) {
    return (
      <PageBody>
        <ErrorState error={overview.error} onRetry={() => overview.refetch()} />
      </PageBody>
    );
  }

  const { corpus, evidence, build } = overview.data;
  const statuses = evidence
    ? Object.entries(evidence.fact_states_by_status)
        .sort((a, b) => b[1] - a[1])
        .map(([key, value]) => ({ key, label: factStatus(key).label, value, note: factStatus(key).note }))
    : [];
  const types = Object.entries(corpus.documents_by_type)
    .sort((a, b) => b[1] - a[1])
    .map(([key, value]) => ({ key, label: docType(key), value }));

  return (
    <PageBody wide>
      <PageHeader
        title="Overview"
        description="What the knowledge base holds, how its evidence was judged, and how the latest evaluation of the model answering here went. Every number here comes from the API."
        meta={
          <>
            {corpus.last_ingestion?.finished_at && <Badge>ingested {date(corpus.last_ingestion.finished_at)}</Badge>}
            {build && <Badge>build {build.slice(0, 10)}</Badge>}
          </>
        }
      />

      <div className="mt-8 grid auto-rows-[minmax(132px,auto)] gap-3 md:grid-cols-4">
        <MetricTile
          className="md:col-span-2 md:row-span-2"
          tone="ink"
          label="Public documents judged"
          value={<span className="text-[clamp(3rem,7vw,5.5rem)]">{number(corpus.documents)}</span>}
          hint={`${number(corpus.dated)} dated, ${number(corpus.undated)} undated. ${number(corpus.restricted_documents_excluded)} more are excluded from customer answers.`}
        />
        <MetricTile label="Passages" value={number(corpus.passages)} hint="the unit every citation points to" />
        <MetricTile
          label="Verified claims"
          value={evidence ? number(evidence.claims) : <UnavailableMetric label="Not loaded" />}
          hint="each checked word for word against its passage"
        />
        <MetricTile
          tone="aqua"
          label="Changelog events"
          value={evidence ? number(evidence.change_events) : <UnavailableMetric label="Not loaded" />}
          hint={evidence ? `${number(evidence.aliases)} renames tracked` : undefined}
        />
        <MetricTile
          tone={evidence && evidence.conflicts.unresolved > 0 ? "amber" : "plain"}
          label="Disagreements found"
          value={evidence ? number(evidence.conflicts.resolved + evidence.conflicts.unresolved) : <UnavailableMetric label="Not loaded" />}
          hint={evidence ? `${evidence.conflicts.resolved} settled, ${evidence.conflicts.unresolved} left open` : undefined}
        />
      </div>

      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <MetricTile
          label="Changelog agrees with the newest page"
          definition="On keys the changelog covers, how often the most recent dated page states the changelog's current value. A check on the anchor the judgement relies on."
          value={evidence && evidence.anchor_check.keys ? percent(evidence.anchor_check.agreeing / evidence.anchor_check.keys, 0) : <UnavailableMetric />}
          hint={evidence ? `${evidence.anchor_check.agreeing} of ${evidence.anchor_check.keys} keys` : undefined}
        />
        <MetricTile
          label="Injected instructions quarantined"
          value={number(corpus.quarantined_spans)}
          hint="removed from the evidence; the rest of each page is kept"
          tone="lavender"
        />
        <MetricTile
          label="Facts judged"
          value={evidence ? number(evidence.fact_states) : <UnavailableMetric label="Not loaded" />}
          hint="one per property and condition"
        />
      </div>

      <div className="mt-10 grid gap-10 lg:grid-cols-2">
        <Section title="How each fact was settled" description="Hover a row for what the status means." className="mt-0">
          {statuses.length ? (
            <StackedBar parts={statuses} label="Fact states by resolution status" />
          ) : (
            <UnavailableMetric label="The evidence is not loaded yet." />
          )}
          <Link href="/app/evidence" className="mt-4 inline-block text-body-s underline underline-offset-4">
            Browse the facts
          </Link>
        </Section>
        <Section title="Documents by type" description="Types are recognised from structure, not from file names." className="mt-0">
          <BarList rows={types} label="Documents by type" />
          <Link href="/app/knowledge" className="mt-4 inline-block text-body-s underline underline-offset-4">
            Browse the documents
          </Link>
        </Section>
      </div>

      <Section title="Latest evaluation" description="Measured on our own test questions, including the ones we expect to fail.">
        <EvaluationHeadline />
      </Section>

      <div className="grid gap-10 lg:grid-cols-2">
        <Section title="Activity" description="Questions answered through the API. Aggregates only; no question is shown.">
          <Activity />
        </Section>
        <Section title="Topics" description="Grouped from the public documents.">
          <div className="flex flex-wrap gap-2">
            {corpus.topics.map((topic) => (
              <Link
                key={topic.label}
                href={`/app/knowledge?q=${encodeURIComponent(topic.label)}`}
                className="rounded-pill border border-line-strong px-3 py-1 text-body-s transition-colors hover:bg-surface-raised"
              >
                {topic.label} <span className="font-mono text-mono-s text-muted">{topic.documents}</span>
              </Link>
            ))}
            {corpus.topics.length === 0 && <UnavailableMetric label="No topics recorded" />}
          </div>
        </Section>
      </div>
    </PageBody>
  );
}
