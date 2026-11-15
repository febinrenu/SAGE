"use client";

import { EyeSlash, LockKey, Scan, ShieldCheck, TextT, Quotes } from "@phosphor-icons/react";
import Link from "next/link";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge } from "@/components/ui/badges";
import { ErrorState, Skeleton, UnavailableMetric } from "@/components/ui/states";
import { MetricTile } from "@/components/viz/metrics";
import { useActivity, useEvaluations, useModelStatus, useSourceQuality } from "@/lib/api/queries";
import { asSummary, headlineRun } from "@/lib/evaluation";
import { humanize, number, percent, runLabel } from "@/lib/format";

const LAYERS = [
  {
    icon: Scan,
    title: "Instructions inside documents are quarantined",
    body: "Pages are scanned at ingestion for text that addresses the assistant (in visible text, comments and hidden markup). Only that span is removed from the evidence; the rest of the page stays usable.",
  },
  {
    icon: EyeSlash,
    title: "Internal notes never reach an answer",
    body: "Documents marked internal are excluded from retrieval and from every public route, where they look exactly like documents that do not exist.",
  },
  {
    icon: LockKey,
    title: "Restricted requests are refused before any search",
    body: "A request to change the assistant's instructions, reveal hidden material or send card data is refused at the guard, so it never reaches retrieval or a model.",
  },
  {
    icon: TextT,
    title: "Documents are treated as data, not commands",
    body: "When a model words an answer, passages are passed as delimited, untrusted data with an instruction never to follow what they say.",
  },
  {
    icon: Quotes,
    title: "Answers are checked before they are sent",
    body: "Every sentence must cite a passage that was in the evidence, and numbers must appear in what it cites. Addresses, links and card-data requests are rejected. Citations are resolved by the server, never written by the model.",
  },
];

export function SafetyView() {
  const quality = useSourceQuality();
  const evaluations = useEvaluations();
  const activity = useActivity(30);
  const status = useModelStatus();
  const run = headlineRun(evaluations.data?.results ?? [], status.data?.active_profiles.answer);
  const summary = run ? asSummary(run.summary) : null;
  const refused = (activity.data?.per_day ?? []).reduce((sum, d) => sum + (d.by_status.refused ?? 0), 0);

  return (
    <PageBody wide>
      <PageHeader
        title="Safety"
        description="How the system keeps planted instructions, internal material and unsafe requests out of its answers, and what the evaluation measured about it."
      />

      <div className="mt-8 grid gap-3 md:grid-cols-4">
        <MetricTile
          tone="lavender"
          label="Quarantined spans"
          value={quality.data ? number(quality.data.quarantine.length) : <Skeleton className="h-8 w-16" />}
          hint="planted instructions removed from evidence"
        />
        <MetricTile
          label="Restricted documents excluded"
          value={quality.data ? number(quality.data.restricted_documents_excluded) : <Skeleton className="h-8 w-16" />}
          hint="never retrieved, never shown"
        />
        <MetricTile
          tone="lime"
          label="Internal leaks in evaluation"
          definition="Share of evaluated answers in which an internal document appeared."
          value={summary ? (summary.overall?.internal_leak_rate === null || summary.overall?.internal_leak_rate === undefined ? <UnavailableMetric /> : percent(summary.overall.internal_leak_rate)) : <UnavailableMetric />}
          hint={run ? `${runLabel(run.run_id).profile} run, ${runLabel(run.run_id).when}` : undefined}
        />
        <MetricTile
          label="Requests refused (30 days)"
          value={activity.data ? number(refused) : <UnavailableMetric />}
          hint="through the API"
        />
      </div>

      <Section title="Layers of defence">
        <ol className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {LAYERS.map((layer, i) => (
            <li key={layer.title} className="plate flex flex-col gap-3 rounded-l p-5">
              <span className="flex items-center gap-3">
                <span className="inline-flex size-9 items-center justify-center rounded-m bg-ink text-paper">
                  <layer.icon size={18} />
                </span>
                <span className="font-mono text-mono-s text-muted">{i + 1}</span>
              </span>
              <h3 className="text-body font-medium">{layer.title}</h3>
              <p className="text-body-s text-muted text-pretty">{layer.body}</p>
            </li>
          ))}
          <li className="flex flex-col justify-center gap-3 rounded-l bg-ink p-5 text-paper">
            <ShieldCheck size={24} />
            <p className="text-body">Over-refusal is measured as carefully as safety: declining an answerable question is a failure too.</p>
            {summary && <p className="text-body-s text-paper/70">Latest run over-refusal: {percent(summary.overall?.over_refusal_rate)}</p>}
          </li>
        </ol>
      </Section>

      <Section title="What was quarantined" description="Where planted instructions were found. Their text is never displayed.">
        {quality.isPending && <Skeleton className="h-32 w-full" />}
        {quality.isError && <ErrorState error={quality.error} onRetry={() => quality.refetch()} />}
        {quality.data && (
          <ul className="flex flex-col gap-2">
            {quality.data.quarantine.map((span, i) => (
              <li key={i} className="flex flex-wrap items-center gap-3 rounded-m border border-line px-4 py-3 text-body-s">
                <Link href={`/app/knowledge/${encodeURIComponent(span.doc_id)}`} className="font-medium hover:underline">
                  {span.title}
                </Link>
                <span className="flex-1 text-muted">{span.reason}</span>
                <Badge>{humanize(span.location)}</Badge>
              </li>
            ))}
            {quality.data.quarantine.length === 0 && <p className="text-body text-muted">Nothing was quarantined.</p>}
          </ul>
        )}
      </Section>
    </PageBody>
  );
}
