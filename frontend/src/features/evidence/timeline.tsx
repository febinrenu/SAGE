"use client";

import { ArrowRight } from "@phosphor-icons/react";
import Link from "next/link";
import { useState } from "react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge, Mono } from "@/components/ui/badges";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { PassageDrawer, type PassageTarget } from "@/features/ask/passage-drawer";
import { useChanges } from "@/lib/api/queries";
import type { ChangeEvent } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { date, humanize } from "@/lib/format";

const KIND_TONE: Record<string, string> = {
  changed: "bg-ink text-paper",
  added_limit: "bg-ink text-paper",
  renamed: "bg-lavender",
  deprecated: "bg-amber/70 text-[#0d0e0e]",
  removed: "bg-charcoal text-paper",
  removed_feature: "bg-charcoal text-paper",
  launched: "bg-lime text-[#0d0e0e]",
};

function EventCard({ event, onOpen }: { event: ChangeEvent; onOpen: (t: PassageTarget) => void }) {
  return (
    <li className="relative pl-8">
      <span aria-hidden className="absolute left-[7px] top-2 size-3 rotate-45 bg-lime ring-1 ring-ink" />
      <div className="plate flex flex-col gap-2 rounded-m p-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className={cn("rounded-pill px-2 py-0.5 text-mono-s", KIND_TONE[event.kind] ?? "bg-surface-sunken")}>{humanize(event.kind)}</span>
          <span className="text-body font-medium">
            {event.subject}
            {event.attribute ? <span className="text-muted"> {event.attribute}</span> : null}
          </span>
          {event.scope.map(([k, v]) => (
            <Badge key={k}>
              {k}: {v}
            </Badge>
          ))}
        </div>
        {(event.old_value || event.new_value) && (
          <p className="flex flex-wrap items-center gap-2 text-body-s">
            <span className="frosted rounded-xs px-1.5 py-0.5">{event.old_value ?? "not stated"}</span>
            <ArrowRight size={14} />
            <span className="rounded-xs bg-lime/60 px-1.5 py-0.5 font-medium text-[#0d0e0e]">{event.new_value ?? "not stated"}</span>
            {event.sunset_date && <span className="text-muted">sunset {date(event.sunset_date)}</span>}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3 text-body-s">
          <button type="button" onClick={() => onOpen({ docId: event.doc_id, passageId: event.passage_id })} className="underline underline-offset-4">
            Read the entry
          </button>
          {event.fact_key && (
            <Link href={`/app/evidence/facts/${event.fact_key}`} className="text-muted underline underline-offset-4 hover:text-text">
              The fact it settles
            </Link>
          )}
        </div>
      </div>
    </li>
  );
}

export function TimelineView() {
  const changes = useChanges();
  const [passage, setPassage] = useState<PassageTarget | null>(null);

  if (changes.isPending) {
    return (
      <PageBody>
        <Skeleton className="h-10 w-1/3" />
        <Skeleton className="mt-8 h-96 w-full" />
      </PageBody>
    );
  }
  if (changes.isError) {
    return (
      <PageBody>
        <ErrorState error={changes.error} onRetry={() => changes.refetch()} />
      </PageBody>
    );
  }
  const { events, aliases, unparsed } = changes.data;
  const byYear = new Map<string, ChangeEvent[]>();
  for (const event of [...events].reverse()) {
    const year = event.effective_date.slice(0, 4);
    byYear.set(year, [...(byYear.get(year) ?? []), event]);
  }

  return (
    <PageBody>
      <PageHeader
        title="Change timeline"
        description="The changelog read as dated events. Each verified change anchors the judgement of every page that states the same fact: pages written before it are history, pages written after it that still state the old value are out of date."
        meta={
          <>
            <Badge>{events.length} events</Badge>
            <Badge tone="lavender">{aliases.length} renames</Badge>
            <Badge tone={unparsed.length ? "amber" : "neutral"}>{unparsed.length} entries without an event</Badge>
          </>
        }
      />

      {aliases.length > 0 && (
        <Section title="Renames" description="A renamed product or plan is the same thing under a new name, never a contradiction.">
          <ul className="flex flex-wrap gap-2">
            {aliases.map((alias) => (
              <li key={`${alias.alias}-${alias.valid_from}`} className="flex items-center gap-2 rounded-pill border border-line-strong px-3 py-1.5 text-body-s">
                <span className="text-muted line-through decoration-graphite/50">{alias.alias}</span>
                <ArrowRight size={13} />
                <span className="font-medium">{alias.entity}</span>
                <span className="font-mono text-mono-s text-muted">{alias.valid_from}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section title="Events, newest first">
        <div className="flex flex-col gap-8">
          {[...byYear.entries()].map(([year, list]) => (
            <div key={year} className="grid gap-4 md:grid-cols-[96px_1fr]">
              <p className="text-display-l leading-none text-muted/60 md:sticky md:top-24 md:self-start">{year}</p>
              <ol className="relative flex flex-col gap-3 before:absolute before:left-[12px] before:top-2 before:bottom-2 before:w-px before:bg-line-strong">
                {list.map((event) => (
                  <EventCard key={event.event_id} event={event} onOpen={setPassage} />
                ))}
              </ol>
            </div>
          ))}
        </div>
      </Section>

      <Section
        title="Entries that yielded no event"
        description="A changelog entry whose values could not be verified word for word is recorded here instead of being dropped silently."
      >
        {unparsed.length === 0 ? (
          <p className="text-body text-muted">Every changelog entry produced a verified event.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {unparsed.map((entry) => (
              <li key={entry.passage_id} className="rounded-m border border-amber/60 p-4 text-body-s">
                <div className="mb-1 flex flex-wrap items-center gap-2">
                  <Mono>{entry.passage_id}</Mono>
                  <span className="text-muted">{date(entry.entry_date)}</span>
                  <Badge tone="amber">{entry.reason}</Badge>
                </div>
                <p>{entry.text}</p>
              </li>
            ))}
          </ul>
        )}
      </Section>
      <PassageDrawer target={passage} onClose={() => setPassage(null)} />
    </PageBody>
  );
}
