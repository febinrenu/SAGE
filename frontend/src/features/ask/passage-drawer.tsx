"use client";

import { ArrowSquareOut } from "@phosphor-icons/react";
import Link from "next/link";
import { useEffect, useRef } from "react";

import { Badge, Mono } from "@/components/ui/badges";
import { buttonClass } from "@/components/ui/button";
import { Drawer } from "@/components/ui/overlay";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { useDocument } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { date, docType } from "@/lib/format";

export interface PassageTarget {
  docId: string;
  passageId: string;
  title?: string;
}

/**
 * Opens the cited document at the cited passage, highlighted, with its neighbours for context.
 * Text shown is the document's published passage; quarantined text never appears.
 */
export function PassageDrawer({ target, onClose }: { target: PassageTarget | null; onClose: () => void }) {
  const document = useDocument(target?.docId ?? null);
  const listRef = useRef<HTMLOListElement>(null);

  useEffect(() => {
    if (!target || !document.data || !listRef.current) return;
    const node = listRef.current.querySelector<HTMLElement>(`[data-passage="${CSS.escape(target.passageId)}"]`);
    if (node) {
      node.scrollIntoView({ block: "center", behavior: "instant" as ScrollBehavior });
      node.focus({ preventScroll: true });
    }
  }, [target, document.data]);

  const doc = document.data;
  const index = doc?.passages.findIndex((p) => p.passage_id === target?.passageId) ?? -1;
  const window_ = doc && index >= 0 ? doc.passages.slice(Math.max(0, index - 3), index + 4) : (doc?.passages ?? []);

  return (
    <Drawer
      open={Boolean(target)}
      onOpenChange={(open) => !open && onClose()}
      title={doc?.title ?? target?.title ?? "Passage"}
      description={
        doc ? (
          <span className="flex flex-wrap items-center gap-2">
            <span>{docType(doc.doc_type)}</span>
            <span aria-hidden>/</span>
            <span>{doc.is_dated ? date(doc.stated_date) : "Undated"}</span>
          </span>
        ) : undefined
      }
    >
      {document.isPending && target && (
        <div className="flex flex-col gap-3">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
      )}
      {document.isError && <ErrorState error={document.error} onRetry={() => document.refetch()} />}
      {doc && (
        <div className="flex flex-col gap-4">
          {doc.staleness >= 0.5 && (
            <p className="frosted rounded-m border border-line px-4 py-3 text-body-s">
              Later changes contradict much of what this page states. Its values are kept as history, not as answers.
            </p>
          )}
          <ol ref={listRef} className="flex flex-col gap-2">
            {window_.map((passage) => {
              const cited = passage.passage_id === target?.passageId;
              return (
                <li
                  key={passage.passage_id}
                  data-passage={passage.passage_id}
                  tabIndex={cited ? -1 : undefined}
                  className={cn(
                    "rounded-m border px-4 py-3 outline-none",
                    cited ? "passage-target border-ink bg-surface shadow-soft" : "border-line text-muted",
                  )}
                >
                  <div className="mb-1.5 flex flex-wrap items-center gap-2">
                    <Mono>{passage.passage_id}</Mono>
                    {cited && <Badge tone="accent">Cited</Badge>}
                    {passage.heading_path.length > 0 && (
                      <span className="text-body-s text-muted">{passage.heading_path.join(" / ")}</span>
                    )}
                  </div>
                  <p className={cn("text-body whitespace-pre-line", cited && "text-text")}>{passage.text}</p>
                  {(passage.author || passage.date) && (
                    <p className="mt-1.5 text-body-s text-muted">
                      {[passage.author, passage.date ? date(passage.date) : null].filter(Boolean).join(", ")}
                    </p>
                  )}
                </li>
              );
            })}
          </ol>
          <Link
            href={`/app/knowledge/${encodeURIComponent(doc.doc_id)}#${encodeURIComponent(target?.passageId ?? "")}`}
            className={buttonClass("ghost", "s", "self-start")}
          >
            Open the whole document <ArrowSquareOut size={14} />
          </Link>
        </div>
      )}
    </Drawer>
  );
}
