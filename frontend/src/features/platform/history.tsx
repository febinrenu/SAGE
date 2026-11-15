"use client";

import { MagnifyingGlass, Trash } from "@phosphor-icons/react";
import Link from "next/link";
import { useState } from "react";

import { PageBody, PageHeader } from "@/components/shell/page";
import { StatusBadge } from "@/components/ui/badges";
import { Button, buttonClass } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";
import { date } from "@/lib/format";
import { clearHistory, forgetConversation, useHistory } from "@/lib/storage/history";
import { toast } from "@/components/ui/toast";

export function HistoryView() {
  const history = useHistory();
  const [query, setQuery] = useState("");
  const [confirming, setConfirming] = useState(false);
  const shown = history.filter((entry) => entry.firstQuestion.toLowerCase().includes(query.trim().toLowerCase()));

  return (
    <PageBody>
      <PageHeader
        title="History"
        description="Conversations started in this browser. They are listed only here: without accounts, a shared list would show every visitor's questions to everyone."
        actions={
          history.length > 0 ? (
            confirming ? (
              <span className="flex items-center gap-2">
                <span className="text-body-s text-muted">Remove all {history.length}?</span>
                <Button size="s" variant="ink" onClick={() => { clearHistory(); setConfirming(false); toast("History cleared"); }}>
                  Clear history
                </Button>
                <Button size="s" onClick={() => setConfirming(false)}>
                  Keep
                </Button>
              </span>
            ) : (
              <Button size="s" onClick={() => setConfirming(true)}>
                <Trash size={14} /> Clear history
              </Button>
            )
          ) : undefined
        }
      />
      {history.length === 0 ? (
        <EmptyState
          title="No conversations yet"
          className="mt-8"
          action={
            <Link href="/app/ask" className={buttonClass("primary", "s")}>
              Ask a question
            </Link>
          }
        >
          Questions you ask from this browser are listed here so you can reopen them.
        </EmptyState>
      ) : (
        <>
          <label className="mt-6 flex h-10 max-w-[420px] items-center gap-2 rounded-pill border border-line-strong bg-surface-raised px-4 focus-within:border-ink">
            <MagnifyingGlass size={16} className="text-muted" />
            <span className="sr-only">Search your questions</span>
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search your questions" className="h-full flex-1 bg-transparent text-body outline-none placeholder:text-muted" />
          </label>
          <ul className="mt-4 divide-y divide-line rounded-l border border-line">
            {shown.map((entry) => (
              <li key={entry.id} className="flex items-center gap-4 px-5 py-4">
                <Link href={`/app/ask/${entry.id}`} className="min-w-0 flex-1">
                  <span className="block truncate text-body hover:underline">{entry.firstQuestion}</span>
                  <span className="mt-1 block text-body-s text-muted">
                    {date(entry.updatedAt)}, {entry.turns} question{entry.turns === 1 ? "" : "s"}
                  </span>
                </Link>
                <StatusBadge status={entry.lastStatus} />
                <button
                  type="button"
                  onClick={() => { forgetConversation(entry.id); toast("Removed from this browser"); }}
                  aria-label={`Remove "${entry.firstQuestion}" from history`}
                  className="rounded-pill p-2 text-muted hover:bg-surface-sunken hover:text-text"
                >
                  <Trash size={16} />
                </button>
              </li>
            ))}
            {shown.length === 0 && <li className="px-5 py-4 text-body-s text-muted">No question matches.</li>}
          </ul>
        </>
      )}
    </PageBody>
  );
}
