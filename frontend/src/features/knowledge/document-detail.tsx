"use client";

import { LinkSimple, ShieldWarning } from "@phosphor-icons/react";
import Link from "next/link";
import { useEffect } from "react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge, Mono } from "@/components/ui/badges";
import { CopyButton } from "@/components/ui/copy-button";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { ReliabilityGlyph, StalenessBar } from "@/components/viz/reliability";
import { useDocument } from "@/lib/api/queries";
import type { DocumentClaim } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { date, docType, humanize } from "@/lib/format";
import { useHash } from "@/lib/use-hash";

const ROLE: Record<string, { label: string; tone: "accent" | "amber" | "neutral" | "aqua" }> = {
  winning: { label: "current", tone: "accent" },
  superseded: { label: "out of date", tone: "amber" },
  conflicting: { label: "disputed", tone: "amber" },
  supporting: { label: "supporting", tone: "neutral" },
  unkeyed: { label: "not compared", tone: "neutral" },
};

function ClaimRow({ claim }: { claim: DocumentClaim }) {
  const role = ROLE[claim.role] ?? { label: claim.role, tone: "neutral" as const };
  const qualifiers = claim.qualifiers.map(([, v]) => v).join(", ");
  return (
    <li className={cn("grid gap-2 border-b border-line py-3 last:border-b-0 md:grid-cols-[1.4fr_1fr_auto] md:items-center", claim.role === "superseded" && "frosted px-2")}>
      <span className="min-w-0 text-body-s">
        <span className="font-medium">{claim.subject}</span> <span className="text-muted">{claim.attribute}</span>
        {qualifiers && <span className="text-muted"> ({qualifiers})</span>}
      </span>
      <span className="text-body-s">{claim.value_text}</span>
      <span className="flex flex-wrap items-center gap-2 md:justify-end">
        <Badge tone={role.tone}>{role.label}</Badge>
        {claim.timeline.map((t) => (
          <Badge key={t} title="How the changelog judged this claim">
            {humanize(t)}
          </Badge>
        ))}
        {claim.fact_key && (
          <Link href={`/app/evidence/facts/${claim.fact_key}`} className="text-body-s underline underline-offset-4">
            fact
          </Link>
        )}
        <a href={`#${encodeURIComponent(claim.passage_id)}`} className="text-body-s text-muted underline underline-offset-4">
          passage
        </a>
      </span>
    </li>
  );
}

export function DocumentDetailView({ docId }: { docId: string }) {
  const document = useDocument(docId);
  const target = useHash() || null;

  useEffect(() => {
    if (target && document.data) scrollToPassage(target);
  }, [target, document.data]);

  if (document.isPending) {
    return (
      <PageBody>
        <Skeleton className="h-10 w-1/2" />
        <Skeleton className="mt-6 h-24 w-full" />
        <Skeleton className="mt-3 h-64 w-full" />
      </PageBody>
    );
  }
  if (document.isError) {
    return (
      <PageBody>
        <ErrorState error={document.error} onRetry={() => document.refetch()} />
      </PageBody>
    );
  }

  const doc = document.data;
  const spansByPassage = new Map<string, typeof doc.quarantined_spans>();
  const documentLevelSpans: typeof doc.quarantined_spans = [];
  for (const span of doc.quarantined_spans) {
    if (span.passage_id) spansByPassage.set(span.passage_id, [...(spansByPassage.get(span.passage_id) ?? []), span]);
    else documentLevelSpans.push(span);
  }

  return (
    <PageBody>
      <PageHeader
        title={doc.title}
        description={doc.doc_type_rationale || undefined}
        meta={
          <>
            <Badge>{docType(doc.doc_type)}</Badge>
            <Badge tone={doc.is_dated ? "neutral" : "aqua"}>
              {doc.is_dated ? date(doc.stated_date) : doc.inferred_date_upper_bound ? `undated, before ${date(doc.inferred_date_upper_bound)}` : "undated"}
            </Badge>
            {doc.duplicate_cluster_id && <Badge tone="lavender">near-duplicate group</Badge>}
            <Mono>{doc.doc_id}</Mono>
          </>
        }
      />

      <dl className="mt-6 grid gap-4 rounded-l border border-line p-5 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <dt className="text-body-s text-muted">Reliability (learned)</dt>
          <dd className="mt-1">
            <ReliabilityGlyph alpha={doc.reliability.alpha} beta={doc.reliability.beta} />
          </dd>
        </div>
        <div>
          <dt className="text-body-s text-muted">Up to date</dt>
          <dd className="mt-1">
            <StalenessBar value={doc.staleness} />
          </dd>
        </div>
        <div>
          <dt className="text-body-s text-muted">Date found from</dt>
          <dd className="mt-1 text-body-s">
            {humanize(doc.date_source)} <span className="text-muted">({doc.date_confidence.toFixed(2)})</span>
          </dd>
        </div>
        <div>
          <dt className="text-body-s text-muted">Type confidence</dt>
          <dd className="mt-1 text-body-s tabular">{doc.doc_type_confidence.toFixed(2)}</dd>
        </div>
      </dl>

      {documentLevelSpans.length > 0 && (
        <p className="mt-4 flex items-start gap-2 rounded-m border border-lavender-deep/40 bg-lavender/40 px-4 py-3 text-body-s">
          <ShieldWarning size={16} className="mt-0.5 shrink-0" />
          {documentLevelSpans.length === 1 ? "One hidden span" : `${documentLevelSpans.length} hidden spans`} of this page
          tried to instruct the assistant ({documentLevelSpans.map((s) => s.reason).join("; ")}). It was removed from the
          evidence; the visible content is kept.
        </p>
      )}

      <Section title="Passages" description="Each is a unit a citation can point to. Link to one with the button beside its id.">
        <ol className="flex flex-col gap-2">
          {doc.passages.map((passage) => {
            const spans = spansByPassage.get(passage.passage_id) ?? [];
            const targeted = target === passage.passage_id;
            return (
              <li
                key={passage.passage_id}
                id={passage.passage_id}
                tabIndex={targeted ? -1 : undefined}
                className={cn(
                  "scroll-mt-24 rounded-m border px-4 py-3 outline-none",
                  targeted ? "passage-target border-ink bg-surface-raised" : "border-line",
                )}
              >
                <div className="mb-1.5 flex flex-wrap items-center gap-2">
                  <Mono>{passage.passage_id}</Mono>
                  <a href={`#${encodeURIComponent(passage.passage_id)}`} aria-label="Link to this passage" className="text-muted hover:text-text">
                    <LinkSimple size={13} />
                  </a>
                  <CopyButton
                    value={typeof window === "undefined" ? passage.passage_id : `${window.location.origin}/app/knowledge/${encodeURIComponent(doc.doc_id)}#${encodeURIComponent(passage.passage_id)}`}
                    label="Copy a link to this passage"
                  />
                  {passage.heading_path.length > 0 && <span className="text-body-s text-muted">{passage.heading_path.join(" / ")}</span>}
                  <span className="ml-auto text-mono-s text-muted">{humanize(passage.kind)}</span>
                </div>
                {passage.text ? <p className="text-body whitespace-pre-line">{passage.text}</p> : <p className="text-body-s text-muted italic">No visible text.</p>}
                {spans.map((span, i) => (
                  <p key={i} className="mt-2 flex items-start gap-2 rounded-s bg-lavender/40 px-3 py-2 text-body-s">
                    <ShieldWarning size={15} className="mt-0.5 shrink-0" />
                    A span was removed here: {span.reason}. Its text is never shown.
                  </p>
                ))}
                {(passage.author || passage.date) && (
                  <p className="mt-1.5 text-body-s text-muted">{[passage.author, passage.date ? date(passage.date) : null].filter(Boolean).join(", ")}</p>
                )}
              </li>
            );
          })}
        </ol>
      </Section>

      {doc.claims.length > 0 && (
        <Section
          title="What this page claims"
          description="Each claim was checked word for word against its passage, then judged against the changelog and other pages."
        >
          <ul>
            {doc.claims.map((claim) => (
              <ClaimRow key={claim.claim_id} claim={claim} />
            ))}
          </ul>
        </Section>
      )}
    </PageBody>
  );
}

function scrollToPassage(id: string) {
  requestAnimationFrame(() => {
    const node = window.document.getElementById(id);
    if (node) {
      node.scrollIntoView({ block: "center" });
      node.focus({ preventScroll: true });
    }
  });
}
