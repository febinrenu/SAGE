"use client";

import { useState } from "react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Mono } from "@/components/ui/badges";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { FactConstellation } from "@/components/viz/constellation";
import { PassageDrawer, type PassageTarget } from "@/features/ask/passage-drawer";
import { ConflictCard } from "@/features/ask/response-card";
import { useFact } from "@/lib/api/queries";
import type { FactClaim } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { date, factStatus, humanFact, humanize } from "@/lib/format";

import { StatusChip, valueText } from "./facts";

function ClaimGroup({
  title,
  description,
  claims,
  frosted,
  onOpen,
}: {
  title: string;
  description: string;
  claims: FactClaim[];
  frosted?: boolean;
  onOpen: (claim: FactClaim) => void;
}) {
  if (claims.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      <div>
        <h3 className="text-body font-medium">{title}</h3>
        <p className="text-body-s text-muted">{description}</p>
      </div>
      <ul className="flex flex-col gap-2">
        {claims.map((claim) => (
          <li key={claim.claim_id}>
            <button
              type="button"
              onClick={() => onOpen(claim)}
              className={cn(
                "grid w-full gap-1 rounded-m border border-line px-4 py-3 text-left transition-colors hover:border-line-strong md:grid-cols-[1fr_auto] md:items-center",
                frosted && "frosted",
              )}
            >
              <span className="text-body font-medium">{claim.value_text}</span>
              <span className="flex flex-wrap items-center gap-2 text-body-s text-muted md:justify-end">
                <Mono>{claim.doc_id}</Mono>
                <span>{claim.asserted_at ? date(claim.asserted_at) : "undated"}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function FactDetailView({ factKey }: { factKey: string }) {
  const fact = useFact(factKey);
  const [passage, setPassage] = useState<PassageTarget | null>(null);
  const open = (claim: FactClaim) => setPassage({ docId: claim.doc_id, passageId: claim.passage_id });

  if (fact.isPending) {
    return (
      <PageBody>
        <Skeleton className="h-10 w-1/2" />
        <Skeleton className="mt-8 h-80 w-full" />
      </PageBody>
    );
  }
  if (fact.isError) {
    return (
      <PageBody>
        <ErrorState error={fact.error} onRetry={() => fact.refetch()} />
      </PageBody>
    );
  }
  const f = fact.data;
  const current = f.current_value_text ?? valueText(f.current_value);
  const unresolved = f.status === "unresolved";
  const hasGraph = f.winning_claims.length + f.superseded_claims.length + f.conflicting_claims.length + f.events.length > 0;

  return (
    <PageBody>
      <PageHeader title={humanFact(f)} meta={<StatusChip status={f.status} />} />

      <div className="mt-8 grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <div className={cn("flex flex-col justify-between gap-4 rounded-l p-6", unresolved ? "bg-amber/25" : "bg-ink text-paper")}>
          <p className={cn("text-body-s", unresolved ? "text-muted" : "text-paper/70")}>
            {unresolved ? "No value is settled" : "Treated as current"}
          </p>
          <p className="text-display-l text-balance">{unresolved ? "Undecided" : current}</p>
          <p className={cn("text-body-s", unresolved ? "text-muted" : "text-paper/70")}>{factStatus(f.status).note}</p>
        </div>
        <div className="plate flex flex-col gap-3 rounded-l p-6">
          <h2 className="text-body font-medium">Why</h2>
          <p className="text-body text-pretty">{f.basis || "No explanation was recorded."}</p>
          <dl className="mt-auto flex flex-wrap gap-x-6 gap-y-1 text-body-s text-muted">
            <div>
              <dt className="inline">Confidence </dt>
              <dd className="inline font-mono tabular text-text">{f.confidence.toFixed(2)}</dd>
            </div>
            <div>
              <dt className="inline">Key </dt>
              <dd className="inline">
                <Mono>{f.fact_key}</Mono>
              </dd>
            </div>
          </dl>
        </div>
      </div>

      {f.conflict && (
        <div className="mt-4">
          <ConflictCard conflict={f.conflict} />
        </div>
      )}

      {hasGraph && (
        <Section
          title="How it was judged"
          description="Every claim about this fact, placed by its role, with the changelog events that decided it. Select a claim to read its passage."
        >
          <div className="plate overflow-hidden rounded-l p-4">
            <FactConstellation
              currentValue={unresolved ? "?" : current}
              winning={f.winning_claims}
              superseded={f.superseded_claims}
              conflicting={f.conflicting_claims}
              relations={f.relations}
              events={f.events}
              onOpenClaim={open}
            />
          </div>
        </Section>
      )}

      <Section title="The claims" description="Each one was verified word for word against the passage it came from.">
        <div className="grid gap-8 md:grid-cols-2">
          <ClaimGroup title="Current" description="State the value treated as current." claims={f.winning_claims} onOpen={open} />
          <ClaimGroup
            title="Out of date"
            description="Were right when written, or were written after a change they missed."
            claims={f.superseded_claims}
            frosted
            onOpen={open}
          />
          <ClaimGroup title="Disputed" description="Disagree, and nothing settles them." claims={f.conflicting_claims} onOpen={open} />
        </div>
        {f.winning_claims.length + f.superseded_claims.length + f.conflicting_claims.length === 0 && (
          <p className="text-body text-muted">This fact comes from the changelog alone; no page states it as a claim.</p>
        )}
      </Section>

      {f.events.length > 0 && (
        <Section title="Changelog entries" description="Dated changes that touch this fact.">
          <ol className="flex flex-col gap-2">
            {f.events.map((event) => (
              <li key={event.event_id} className="flex flex-wrap items-center gap-3 rounded-m border border-line px-4 py-3 text-body-s">
                <span className="font-mono tabular">{event.effective_date}</span>
                <span className="font-medium">{humanize(event.kind)}</span>
                <span className="text-muted">
                  {event.old_value ?? "?"} to {event.new_value ?? "?"}
                </span>
                <button
                  type="button"
                  onClick={() => setPassage({ docId: event.doc_id, passageId: event.passage_id })}
                  className="ml-auto underline underline-offset-4"
                >
                  entry
                </button>
              </li>
            ))}
          </ol>
        </Section>
      )}

      <PassageDrawer target={passage} onClose={() => setPassage(null)} />
    </PageBody>
  );
}
