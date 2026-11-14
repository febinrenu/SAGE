"use client";

import Link from "next/link";
import { useState } from "react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { ErrorState, Skeleton, UnavailableMetric } from "@/components/ui/states";
import { BetaCurve } from "@/components/viz/beta-curve";
import { MetricTile } from "@/components/viz/metrics";
import { ReliabilityGlyph } from "@/components/viz/reliability";
import { useReliability } from "@/lib/api/queries";
import { docType, percent } from "@/lib/format";

export function ReliabilityView() {
  const reliability = useReliability();
  const [showAll, setShowAll] = useState(false);

  if (reliability.isPending) {
    return (
      <PageBody>
        <Skeleton className="h-10 w-1/3" />
        <Skeleton className="mt-8 h-72 w-full" />
      </PageBody>
    );
  }
  if (reliability.isError) {
    return (
      <PageBody>
        <ErrorState error={reliability.error} onRetry={() => reliability.refetch()} />
      </PageBody>
    );
  }
  const { by_type, by_document, anchor_check } = reliability.data;
  const judged = by_document.filter((d) => d.adjudicated > 0);
  const docs = showAll ? judged : judged.slice(0, 25);

  return (
    <PageBody>
      <PageHeader
        title="Reliability"
        description="Nobody wrote down which documents to trust. Each claim that a dated change can judge counts for or against its document and its type, and the counts become a Beta posterior. Types and pages that were often right when it mattered earn more weight."
      />

      <div className="mt-8 grid gap-3 md:grid-cols-3">
        <MetricTile
          tone="lime"
          label="Newest page agrees with the changelog"
          definition="On keys with a value timeline, how often the most recent dated page states the changelog's current value. It checks that the changelog is a sound anchor."
          value={anchor_check.share === null ? <UnavailableMetric /> : percent(anchor_check.share, 0)}
          hint={`${anchor_check.agreeing} of ${anchor_check.keys} keys`}
        />
        <MetricTile
          label="Timeline inconsistencies"
          value={anchor_check.timeline_inconsistencies}
          hint="changes that contradict each other (none means the changelog is internally consistent)"
        />
        <MetricTile label="Pages with judged claims" value={judged.length} hint={`of ${by_document.length} with a reliability score`} />
      </div>

      <Section
        title="By document type"
        description="The shaded curve is the posterior: its peak is how often claims of that type held up, its width how much evidence there was. The line marks the mean."
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {by_type.map((row) => (
            <div key={row.scope_id} className="plate flex flex-col gap-2 rounded-l p-4">
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="text-body font-medium">{docType(row.scope_id)}</h3>
                <span className="font-mono text-mono-s tabular">{row.mean.toFixed(2)}</span>
              </div>
              <BetaCurve alpha={row.alpha} beta={row.beta} />
              <p className="text-body-s text-muted">
                {row.adjudicated} claims judged; Beta({row.alpha.toFixed(0)}, {row.beta.toFixed(0)}); staleness {row.staleness.toFixed(2)}
              </p>
            </div>
          ))}
        </div>
      </Section>

      <Section title="By document" description="Pages with at least one claim a change could judge, most-judged first.">
        <ul className="divide-y divide-line rounded-l border border-line">
          {docs.map((row) => (
            <li key={row.scope_id} className="grid gap-2 px-4 py-3 md:grid-cols-[1fr_auto_auto] md:items-center md:gap-6">
              <Link href={`/app/knowledge/${encodeURIComponent(row.scope_id)}`} className="min-w-0 truncate text-body hover:underline">
                {row.title || row.scope_id}
              </Link>
              <span className="text-body-s text-muted">{row.adjudicated} judged</span>
              <ReliabilityGlyph alpha={row.alpha} beta={row.beta} />
            </li>
          ))}
        </ul>
        {judged.length > 25 && (
          <button type="button" onClick={() => setShowAll((v) => !v)} className="mt-3 text-body-s underline underline-offset-4">
            {showAll ? "Show fewer" : `Show all ${judged.length}`}
          </button>
        )}
      </Section>
    </PageBody>
  );
}
