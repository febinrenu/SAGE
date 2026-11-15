"use client";

import { ArrowRight, Warning } from "@phosphor-icons/react";
import Link from "next/link";

import { PageBody, PageHeader } from "@/components/shell/page";
import { Badge } from "@/components/ui/badges";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { brand } from "@/config/brand";
import { useConflicts } from "@/lib/api/queries";
import type { ConflictRow } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { humanFact, humanize } from "@/lib/format";

function ConflictItem({ conflict }: { conflict: ConflictRow }) {
  const unresolved = conflict.status === "unresolved";
  return (
    <li className={cn("flex flex-col gap-3 rounded-l border p-5", unresolved ? "border-amber bg-amber/10" : "plate")}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="text-body font-medium">{humanFact(conflict)}</h3>
        <Badge tone={unresolved ? "amber" : "neutral"}>{unresolved ? "unresolved" : `settled by ${humanize(conflict.basis)}`}</Badge>
      </div>
      <ul className="flex flex-col gap-1.5">
        {conflict.values.map((value) => (
          <li key={value.value} className="flex flex-wrap items-baseline gap-2 text-body-s">
            <span className="rounded-xs bg-surface-sunken px-1.5 py-0.5 font-medium">{value.value}</span>
            <span className="text-muted">{value.doc_ids.join(", ")}</span>
          </li>
        ))}
      </ul>
      {conflict.resolution && <p className="text-body-s text-muted text-pretty">{conflict.resolution}</p>}
      <Link href={`/app/evidence/facts/${conflict.fact_key}`} className="inline-flex items-center gap-1 self-start text-body-s underline underline-offset-4">
        How it was judged <ArrowRight size={13} />
      </Link>
    </li>
  );
}

export function ConflictsView() {
  const conflicts = useConflicts();
  const rows = conflicts.data?.results ?? [];
  const open = rows.filter((r) => r.status === "unresolved");
  const settled = rows.filter((r) => r.status !== "unresolved");

  return (
    <PageBody wide>
      <PageHeader
        title="Conflicts"
        description="Where the documentation disagrees with itself. Some disagreements are settled by a dated change or by clearly stronger, newer support; the rest stay open, and answers disclose them."
      />
      {conflicts.isPending && <Skeleton className="mt-8 h-96 w-full" />}
      {conflicts.isError && <ErrorState error={conflicts.error} onRetry={() => conflicts.refetch()} className="mt-8" />}
      {conflicts.isSuccess && rows.length === 0 && <EmptyState title="No disagreements were found" className="mt-8" />}
      {conflicts.isSuccess && rows.length > 0 && (
        <div className="mt-8 grid gap-10 lg:grid-cols-2">
          <section>
            <h2 className="mb-1 flex items-center gap-2 text-title-m">
              <Warning size={18} weight="fill" className="text-amber-deep" /> Left open ({open.length})
            </h2>
            <p className="mb-4 text-body-s text-muted">Nothing in the documentation settles these. {brand.name} shows both sides instead of picking one.</p>
            {open.length ? (
              <ul className="flex flex-col gap-3">
                {open.map((c) => (
                  <ConflictItem key={c.fact_key} conflict={c} />
                ))}
              </ul>
            ) : (
              <p className="text-body text-muted">None.</p>
            )}
          </section>
          <section>
            <h2 className="mb-1 text-title-m">Settled ({settled.length})</h2>
            <p className="mb-4 text-body-s text-muted">The outdated side stays visible as history and is never presented as current.</p>
            <ul className="flex flex-col gap-3">
              {settled.map((c) => (
                <ConflictItem key={c.fact_key} conflict={c} />
              ))}
            </ul>
          </section>
        </div>
      )}
    </PageBody>
  );
}
