"use client";

import { CheckCircle, ShieldWarning } from "@phosphor-icons/react";
import Link from "next/link";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge, Mono } from "@/components/ui/badges";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { BarList, MetricTile } from "@/components/viz/metrics";
import { useSourceQuality } from "@/lib/api/queries";
import { date, docType, humanize, number } from "@/lib/format";

function docLink(id: string, title: string) {
  return (
    <Link href={`/app/knowledge/${encodeURIComponent(id)}`} className="font-medium hover:underline">
      {title}
    </Link>
  );
}

export function SourceQualityView() {
  const quality = useSourceQuality();

  if (quality.isPending) {
    return (
      <PageBody>
        <Skeleton className="h-10 w-1/3" />
        <Skeleton className="mt-8 h-40 w-full" />
      </PageBody>
    );
  }
  if (quality.isError) {
    return (
      <PageBody>
        <ErrorState error={quality.error} onRetry={() => quality.refetch()} />
      </PageBody>
    );
  }
  const q = quality.data;
  const sources = Object.entries(q.date_sources)
    .sort((a, b) => b[1] - a[1])
    .map(([key, value]) => ({ key, label: humanize(key), value }));

  return (
    <PageBody>
      <PageHeader
        title="Source quality"
        description="The judgement calls the pipeline made about each document before any question was asked, and where a person overruled it."
      />

      <div className="mt-8 grid gap-3 md:grid-cols-4">
        <MetricTile
          tone={q.overrides.length ? "amber" : "lime"}
          label="Manual corrections"
          value={number(q.overrides.length)}
          hint={q.overrides.length ? "listed below with the reason for each" : "the pipeline needed none"}
        />
        <MetricTile label="Undated pages" value={number(q.undated.length)} hint="never given a guessed date" />
        <MetricTile label="Near-duplicate groups" value={number(q.duplicate_clusters.length)} hint="count once as evidence" />
        <MetricTile
          tone="lavender"
          label="Quarantined spans"
          value={number(q.quarantine.length)}
          hint={`${q.restricted_documents_excluded} restricted documents excluded entirely`}
        />
      </div>

      <Section
        title="Manual corrections"
        description="Every place a person changed what the pipeline decided, with what changed and why. Kept in data/overrides.yaml."
      >
        {q.overrides.length === 0 ? (
          <div className="flex items-start gap-3 rounded-l border border-line bg-lime/25 p-5">
            <CheckCircle size={22} weight="fill" className="mt-0.5 shrink-0 text-lime-deep" />
            <p className="text-body">
              None. Dates, types, audiences, claims and their resolution all come from the documents themselves; nothing
              was corrected by hand.
            </p>
          </div>
        ) : (
          <ul className="flex flex-col gap-2">
            {q.overrides.map((entry, i) => (
              <li key={i} className="rounded-m border border-amber bg-amber/10 p-4 text-body-s">
                <pre className="font-mono text-mono-s whitespace-pre-wrap">{JSON.stringify(entry, null, 2)}</pre>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <div className="grid gap-10 lg:grid-cols-2">
        <Section title="How each date was found" description="A date comes from the page itself; when there is none, the page stays undated." className="mt-12">
          <BarList rows={sources} label="Documents by how their date was found" />
        </Section>
        <Section
          title="Undated pages"
          description="The bound is the latest change the page still describes as current: the page cannot be older than that."
          className="mt-12"
        >
          {q.undated.length === 0 ? (
            <p className="text-body text-muted">Every page states a date.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {q.undated.map((doc) => (
                <li key={doc.doc_id} className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line pb-2 text-body-s last:border-b-0">
                  {docLink(doc.doc_id, doc.title)}
                  <span className="text-muted">{doc.inferred_date_upper_bound ? `before ${date(doc.inferred_date_upper_bound)}` : "no bound found"}</span>
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>

      <Section
        title="Near-duplicates"
        description="Pages whose content and titles nearly match. Agreement between copies is not independent evidence, so each group counts once."
      >
        {q.duplicate_clusters.length === 0 ? (
          <EmptyState title="No near-duplicates" />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {q.duplicate_clusters.map((cluster) => (
              <div key={cluster.cluster_id} className="plate rounded-l p-4">
                <Mono>{cluster.cluster_id}</Mono>
                <ul className="mt-2 flex flex-col gap-1.5">
                  {cluster.documents.map((doc) => (
                    <li key={doc.doc_id} className="flex items-baseline justify-between gap-2 text-body-s">
                      {docLink(doc.doc_id, doc.title)}
                      <span className="shrink-0 text-muted">{date(doc.stated_date)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </Section>

      <Section
        title="Types assigned with low confidence"
        description="Types come from structure (headings, entry dates, tables, forum posts). These were the least certain calls."
      >
        {q.uncertain_types.length === 0 ? (
          <p className="text-body text-muted">Every type was assigned with confidence.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {q.uncertain_types.map((doc) => (
              <li key={doc.doc_id} className="grid gap-1 border-b border-line pb-2 text-body-s last:border-b-0 md:grid-cols-[1.2fr_auto_2fr] md:gap-4">
                {docLink(doc.doc_id, doc.title)}
                <Badge>
                  {docType(doc.doc_type)} {doc.confidence.toFixed(2)}
                </Badge>
                <span className="text-muted">{doc.rationale || "No rationale recorded."}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section
        title="Quarantine log"
        description="Text inside public pages that tried to instruct the assistant. It is removed from the evidence and never displayed; the rest of the page stays usable."
      >
        {q.quarantine.length === 0 ? (
          <p className="text-body text-muted">Nothing was quarantined.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {q.quarantine.map((span, i) => (
              <li key={i} className="flex flex-wrap items-start gap-3 rounded-m border border-lavender-deep/30 bg-lavender/25 p-4 text-body-s">
                <ShieldWarning size={18} className="mt-0.5 shrink-0" />
                <span className="min-w-0 flex-1">
                  {docLink(span.doc_id, span.title)}
                  <span className="block text-muted">{span.reason}</span>
                </span>
                <Badge>{humanize(span.location)}</Badge>
                <Badge>{humanize(span.detector)}</Badge>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </PageBody>
  );
}
