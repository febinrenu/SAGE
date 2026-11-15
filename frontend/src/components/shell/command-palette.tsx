"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Command } from "cmdk";
import * as Dialog from "@radix-ui/react-dialog";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Kbd } from "@/components/ui/badges";
import { keys } from "@/lib/api/queries";
import type { DocumentSummary, FactSummary } from "@/lib/api/types";
import { humanFact } from "@/lib/format";

import { flatNav } from "./nav";

/**
 * Cmd/Ctrl+K: jump to a page, a document or a fact. Searches only data the workspace has
 * already loaded, so opening it never triggers new requests.
 */
export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const router = useRouter();
  const client = useQueryClient();
  const [search, setSearch] = useState("");

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        onOpenChange(!open);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onOpenChange]);

  const documents = client
    .getQueriesData<{ results: DocumentSummary[] }>({ queryKey: ["documents"] })
    .flatMap(([, data]) => data?.results ?? []);
  const uniqueDocs = [...new Map(documents.map((d) => [d.doc_id, d])).values()];
  const facts = client.getQueryData<{ results: FactSummary[] }>(keys.facts)?.results ?? [];

  function go(href: string) {
    onOpenChange(false);
    setSearch("");
    router.push(href);
  }

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-[rgb(13_14_14/0.3)] backdrop-blur-[2px]" />
        <Dialog.Content className="fixed left-1/2 top-[14vh] z-50 w-[min(640px,calc(100vw-32px))] -translate-x-1/2 overflow-hidden rounded-l border border-line bg-surface-raised shadow-float">
          <Dialog.Title className="sr-only">Search the workspace</Dialog.Title>
          <Dialog.Description className="sr-only">Pages, documents and facts</Dialog.Description>
          <Command label="Search the workspace" shouldFilter loop>
            <div className="flex items-center gap-3 border-b border-line px-4">
              <Command.Input
                value={search}
                onValueChange={setSearch}
                placeholder="Search pages, documents and facts"
                className="h-14 w-full bg-transparent text-body outline-none placeholder:text-muted"
              />
              <Kbd>Esc</Kbd>
            </div>
            <Command.List className="max-h-[420px] overflow-y-auto p-2">
              <Command.Empty className="px-3 py-6 text-body-s text-muted">No matches.</Command.Empty>
              <Command.Group heading="Pages" className="px-1 text-body-s [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-muted">
                {flatNav().map((item) => (
                  <Command.Item
                    key={item.href}
                    value={`${item.label} ${item.keywords ?? ""}`}
                    onSelect={() => go(item.href)}
                    className="flex cursor-pointer items-center gap-3 rounded-s px-2 py-2 text-body data-[selected=true]:bg-surface-sunken"
                  >
                    <item.icon size={16} />
                    {item.label}
                  </Command.Item>
                ))}
              </Command.Group>
              {uniqueDocs.length > 0 && (
                <Command.Group heading="Documents" className="px-1 text-body-s [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-muted">
                  {uniqueDocs.slice(0, 200).map((doc) => (
                    <Command.Item
                      key={doc.doc_id}
                      value={`${doc.title} ${doc.doc_id}`}
                      onSelect={() => go(`/app/knowledge/${encodeURIComponent(doc.doc_id)}`)}
                      className="flex cursor-pointer items-center justify-between gap-3 rounded-s px-2 py-2 text-body data-[selected=true]:bg-surface-sunken"
                    >
                      <span className="truncate">{doc.title}</span>
                      <span className="font-mono text-mono-s text-muted">{doc.doc_type.replaceAll("_", " ")}</span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}
              {facts.length > 0 && search.length > 1 && (
                <Command.Group heading="Facts" className="px-1 text-body-s [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-muted">
                  {facts.slice(0, 500).map((fact) => (
                    <Command.Item
                      key={fact.fact_key}
                      value={`${humanFact(fact)} ${fact.fact_key}`}
                      onSelect={() => go(`/app/evidence/facts/${fact.fact_key}`)}
                      className="flex cursor-pointer items-center justify-between gap-3 rounded-s px-2 py-2 text-body data-[selected=true]:bg-surface-sunken"
                    >
                      <span className="truncate">{humanFact(fact)}</span>
                      <span className="font-mono text-mono-s text-muted">{fact.status.replaceAll("_", " ")}</span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}
            </Command.List>
            <div className="flex items-center justify-between border-t border-line px-4 py-2.5 text-mono-s text-muted">
              <span className="flex items-center gap-1.5">
                <Kbd>Enter</Kbd> open
              </span>
              <span className="flex items-center gap-1.5">
                <Kbd>?</Kbd> all shortcuts
              </span>
            </div>
          </Command>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
