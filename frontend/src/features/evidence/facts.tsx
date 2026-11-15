"use client";

import { MagnifyingGlass } from "@phosphor-icons/react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";

import { PageBody, PageHeader } from "@/components/shell/page";
import { Badge } from "@/components/ui/badges";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { brand } from "@/config/brand";
import { useFacts } from "@/lib/api/queries";
import type { FactSummary } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { factStatus, humanFact } from "@/lib/format";

export function valueText(value: unknown): string {
  if (value && typeof value === "object" && "text" in value) return String((value as { text: unknown }).text);
  return "–";
}

export function StatusChip({ status }: { status: string }) {
  const tone =
    status === "unresolved"
      ? "amber"
      : status === "resolved_by_changelog"
        ? "accent"
        : status === "removed" || status === "deprecated"
          ? "ink"
          : status === "consensus" || status === "resolved_by_recency_and_support"
            ? "aqua"
            : "neutral";
  return (
    <Badge tone={tone} title={factStatus(status).note}>
      {factStatus(status).label}
    </Badge>
  );
}

const PAGE = 120;

export function FactsView() {
  const facts = useFacts();
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const status = params.get("status");
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [limit, setLimit] = useState(PAGE);

  const all = useMemo(() => facts.data?.results ?? [], [facts.data]);
  const counts = useMemo(() => {
    const map = new Map<string, number>();
    for (const fact of all) map.set(fact.status, (map.get(fact.status) ?? 0) + 1);
    return [...map.entries()].sort((a, b) => b[1] - a[1]);
  }, [all]);

  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return all
      .filter((f) => !status || f.status === status)
      .filter((f) => !needle || humanFact(f).toLowerCase().includes(needle) || valueText(f.current_value).toLowerCase().includes(needle))
      .sort((a, b) => humanFact(a).localeCompare(humanFact(b)));
  }, [all, status, query]);

  function choose(next: string | null) {
    const sp = new URLSearchParams(params.toString());
    if (next) sp.set("status", next);
    else sp.delete("status");
    router.replace(`${pathname}${sp.size ? `?${sp}` : ""}`, { scroll: false });
    setLimit(PAGE);
  }

  return (
    <PageBody wide>
      <PageHeader
        title="Facts"
        description={`One fact per property and condition (for example a fee on one plan). Each shows the value ${brand.name} treats as current and how that was decided.`}
      />
      {facts.isPending && <Skeleton className="mt-8 h-96 w-full" />}
      {facts.isError && <ErrorState error={facts.error} onRetry={() => facts.refetch()} className="mt-8" />}
      {facts.isSuccess && (
        <>
          <div className="mt-6 flex flex-wrap items-center gap-2">
            <button
              type="button"
              aria-pressed={!status}
              onClick={() => choose(null)}
              className={cn("rounded-pill border px-3.5 py-1.5 text-body-s", !status ? "border-ink bg-ink text-paper" : "border-line-strong hover:bg-surface-raised")}
            >
              All <span className="font-mono text-mono-s opacity-70">{all.length}</span>
            </button>
            {counts.map(([key, count]) => (
              <button
                key={key}
                type="button"
                aria-pressed={status === key}
                onClick={() => choose(status === key ? null : key)}
                title={factStatus(key).note}
                className={cn(
                  "rounded-pill border px-3.5 py-1.5 text-body-s",
                  status === key ? "border-ink bg-ink text-paper" : "border-line-strong hover:bg-surface-raised",
                )}
              >
                {factStatus(key).label} <span className="font-mono text-mono-s opacity-70">{count}</span>
              </button>
            ))}
            <label className="ml-auto flex h-10 min-w-[220px] items-center gap-2 rounded-pill border border-line-strong bg-surface-raised px-4 focus-within:border-ink">
              <MagnifyingGlass size={16} className="text-muted" />
              <span className="sr-only">Filter facts</span>
              <input
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setLimit(PAGE);
                }}
                placeholder="Filter by subject or value"
                className="h-full flex-1 bg-transparent text-body outline-none placeholder:text-muted"
              />
            </label>
          </div>
          <p className="mt-4 text-body-s text-muted" aria-live="polite">
            {shown.length} facts
          </p>
          {shown.length === 0 ? (
            <EmptyState title="No facts match" className="mt-4" />
          ) : (
            <ul className="mt-3 divide-y divide-line rounded-l border border-line bg-surface-raised/60">
              {shown.slice(0, limit).map((fact: FactSummary) => (
                <li key={fact.fact_key}>
                  <Link
                    href={`/app/evidence/facts/${fact.fact_key}`}
                    className="grid gap-2 px-5 py-3 transition-colors hover:bg-surface-sunken/60 md:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_auto] md:items-center"
                  >
                    <span className="min-w-0 truncate text-body">{humanFact(fact)}</span>
                    <span className={cn("min-w-0 truncate text-body-s", fact.status === "unresolved" && "text-muted")}>
                      {fact.status === "unresolved" ? "no value settled" : valueText(fact.current_value)}
                    </span>
                    <StatusChip status={fact.status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
          {shown.length > limit && (
            <button type="button" onClick={() => setLimit((v) => v + PAGE)} className="mt-4 text-body-s underline underline-offset-4">
              Show {Math.min(PAGE, shown.length - limit)} more
            </button>
          )}
        </>
      )}
    </PageBody>
  );
}
