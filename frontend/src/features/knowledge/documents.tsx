"use client";

import { ArrowDown, ArrowUp, MagnifyingGlass } from "@phosphor-icons/react";
import {
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMemo, useRef, useState } from "react";

import { PageBody, PageHeader } from "@/components/shell/page";
import { Badge, Mono } from "@/components/ui/badges";
import { buttonClass } from "@/components/ui/button";
import { EmptyState, ErrorState, ScrollRegion, Skeleton } from "@/components/ui/states";
import { betaSummary, ReliabilityGlyph, StalenessBar } from "@/components/viz/reliability";
import { useDocuments, useOverview, type DocumentFilters } from "@/lib/api/queries";
import type { DocumentSummary } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { date, docType } from "@/lib/format";

function readFilters(params: URLSearchParams): DocumentFilters {
  const flag = (name: string) => (params.get(name) === "true" ? true : params.get(name) === "false" ? false : undefined);
  return {
    type: params.get("type") || undefined,
    dated: flag("dated"),
    stale: flag("stale"),
    q: params.get("q") || undefined,
  };
}

const columns: ColumnDef<DocumentSummary>[] = [
  {
    id: "title",
    header: "Document",
    accessorFn: (d) => d.title,
    cell: ({ row }) => (
      <Link href={`/app/knowledge/${encodeURIComponent(row.original.doc_id)}`} className="group flex min-w-0 flex-col">
        <span className="truncate font-medium group-hover:underline">{row.original.title}</span>
        <Mono className="truncate">{row.original.doc_id}</Mono>
      </Link>
    ),
  },
  {
    id: "type",
    header: "Type",
    accessorFn: (d) => d.doc_type,
    cell: ({ row }) => (
      <span title={`Confidence ${row.original.doc_type_confidence.toFixed(2)}`} className="text-body-s">
        {docType(row.original.doc_type)}
      </span>
    ),
  },
  {
    id: "date",
    header: "Date",
    accessorFn: (d) => d.stated_date ?? d.inferred_date_upper_bound ?? "",
    cell: ({ row }) => {
      const d = row.original;
      if (d.is_dated) return <span className="text-body-s tabular">{date(d.stated_date)}</span>;
      return (
        <span className="text-body-s text-muted" title="No date is stated; the bound comes from the changes the page describes.">
          Undated{d.inferred_date_upper_bound ? `, before ${date(d.inferred_date_upper_bound)}` : ""}
        </span>
      );
    },
  },
  {
    id: "reliability",
    header: "Reliability",
    accessorFn: (d) => betaSummary(d.reliability.alpha, d.reliability.beta).mean,
    cell: ({ row }) => <ReliabilityGlyph alpha={row.original.reliability.alpha} beta={row.original.reliability.beta} />,
  },
  {
    id: "staleness",
    header: "Up to date",
    accessorFn: (d) => d.staleness,
    cell: ({ row }) => <StalenessBar value={row.original.staleness} />,
  },
  {
    id: "topic",
    header: "Topic",
    accessorFn: (d) => d.topic,
    cell: ({ row }) => (
      <span className="flex items-center gap-2 text-body-s">
        <span className="truncate">{row.original.topic || "–"}</span>
        {row.original.duplicate_cluster_id && <Badge title="Near-duplicate of another page">copy</Badge>}
      </span>
    ),
  },
];

const GRID = "grid grid-cols-[minmax(240px,2.4fr)_minmax(120px,1fr)_minmax(150px,1.1fr)_150px_140px_minmax(140px,1fr)] gap-4";

export function DocumentsView() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const filters = useMemo(() => readFilters(params), [params]);
  const documents = useDocuments(filters);
  const overview = useOverview();
  const [sorting, setSorting] = useState<SortingState>([]);
  const [search, setSearch] = useState(filters.q ?? "");
  const scrollRef = useRef<HTMLDivElement>(null);

  function setParam(name: string, value: string | undefined) {
    const next = new URLSearchParams(params.toString());
    if (value) next.set(name, value);
    else next.delete(name);
    router.replace(`${pathname}${next.size ? `?${next}` : ""}`, { scroll: false });
  }

  const data = documents.data?.results ?? [];
  // eslint-disable-next-line react-hooks/incompatible-library -- TanStack Table manages its own memoisation
  const table = useReactTable({
    data,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });
  const rows = table.getRowModel().rows;
  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => 64,
    overscan: 8,
  });

  const types = Object.keys(overview.data?.corpus.documents_by_type ?? {}).sort();

  return (
    <PageBody wide>
      <PageHeader
        title="Knowledge"
        description="Every public document with what the source-quality layer decided about it: type, date, reliability learned from how often its claims held up, and whether later changes made it out of date."
        actions={
          <Link href="/app/knowledge/quality" className={buttonClass("ghost", "s")}>
            Source quality and corrections
          </Link>
        }
      />

      <div className="mt-6 flex flex-wrap items-center gap-2">
        <form
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            setParam("q", search.trim() || undefined);
          }}
          className="flex h-10 min-w-[240px] flex-1 items-center gap-2 rounded-pill border border-line-strong bg-surface-raised px-4 focus-within:border-ink md:max-w-[360px]"
        >
          <MagnifyingGlass size={16} className="text-muted" />
          <label htmlFor="doc-search" className="sr-only">
            Search titles and ids
          </label>
          <input
            id="doc-search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            onBlur={() => setParam("q", search.trim() || undefined)}
            placeholder="Search titles and ids"
            className="h-full flex-1 bg-transparent text-body outline-none placeholder:text-muted"
          />
        </form>
        <label className="flex items-center gap-2 text-body-s text-muted">
          Type
          <select
            value={filters.type ?? ""}
            onChange={(event) => setParam("type", event.target.value || undefined)}
            className="h-10 rounded-pill border border-line-strong bg-surface-raised px-3 text-body text-text"
          >
            <option value="">All</option>
            {types.map((t) => (
              <option key={t} value={t}>
                {docType(t)}
              </option>
            ))}
          </select>
        </label>
        {(
          [
            ["dated", "true", "Dated"],
            ["dated", "false", "Undated"],
            ["stale", "true", "Out of date"],
          ] as const
        ).map(([name, value, label]) => {
          const active = params.get(name) === value;
          return (
            <button
              key={`${name}-${value}`}
              type="button"
              aria-pressed={active}
              onClick={() => setParam(name, active ? undefined : value)}
              className={cn(
                "h-10 rounded-pill border px-4 text-body-s transition-colors",
                active ? "border-ink bg-ink text-paper" : "border-line-strong hover:bg-surface-raised",
              )}
            >
              {label}
            </button>
          );
        })}
        <span className="ml-auto text-body-s text-muted" aria-live="polite">
          {documents.data ? `${documents.data.count} documents` : ""}
        </span>
      </div>

      <ScrollRegion label="Documents table" className="mt-5 rounded-l border border-line bg-surface-raised/60">
        <div className="min-w-[1000px]" role="table" aria-label="Documents" aria-rowcount={rows.length + 1}>
          <div role="rowgroup">
          <div role="row" aria-rowindex={1} className={cn(GRID, "border-b border-line px-5 py-3 text-body-s text-muted")}>
            {table.getHeaderGroups()[0]!.headers.map((header) => {
              const sorted = header.column.getIsSorted();
              return (
                <button
                  key={header.id}
                  type="button"
                  role="columnheader"
                  aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : "none"}
                  onClick={header.column.getToggleSortingHandler()}
                  className="flex items-center gap-1 text-left hover:text-text"
                >
                  {flexRender(header.column.columnDef.header, header.getContext())}
                  {sorted === "asc" && <ArrowUp size={12} />}
                  {sorted === "desc" && <ArrowDown size={12} />}
                </button>
              );
            })}
          </div>
          </div>
          {documents.isPending && (
            <div className="flex flex-col gap-2 p-5">
              {Array.from({ length: 8 }, (_, i) => (
                <Skeleton key={i} className="h-10" />
              ))}
            </div>
          )}
          {documents.isError && <ErrorState error={documents.error} onRetry={() => documents.refetch()} className="m-5" />}
          {documents.isSuccess && rows.length === 0 && (
            <EmptyState title="No documents match" className="m-5">
              Clear a filter or search for something else.
            </EmptyState>
          )}
          <div ref={scrollRef} className="max-h-[calc(100dvh-320px)] min-h-[320px] overflow-y-auto" role="rowgroup">
            <div role="presentation" style={{ height: virtualizer.getTotalSize(), position: "relative" }}>
              {virtualizer.getVirtualItems().map((item) => {
                const row = rows[item.index]!;
                return (
                  <div
                    key={row.id}
                    role="row"
                    aria-rowindex={item.index + 2}
                    className={cn(
                      GRID,
                      "absolute inset-x-0 items-center border-b border-line px-5 transition-colors hover:bg-surface-sunken/60",
                      row.original.staleness >= 0.5 && "frosted",
                    )}
                    style={{ height: item.size, transform: `translateY(${item.start}px)` }}
                  >
                    {row.getVisibleCells().map((cell) => (
                      <div key={cell.id} role="cell" className="min-w-0">
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </div>
                    ))}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </ScrollRegion>
    </PageBody>
  );
}
