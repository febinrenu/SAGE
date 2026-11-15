"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { X } from "@phosphor-icons/react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Kbd } from "@/components/ui/badges";

/** Two-key jumps: press g, then the letter. */
export const JUMPS: { key: string; href: string; label: string }[] = [
  { key: "o", href: "/app", label: "Overview" },
  { key: "a", href: "/app/ask", label: "Ask" },
  { key: "d", href: "/app/knowledge", label: "Documents" },
  { key: "f", href: "/app/evidence", label: "Facts" },
  { key: "c", href: "/app/evidence/conflicts", label: "Conflicts" },
  { key: "t", href: "/app/evidence/timeline", label: "Timeline" },
  { key: "e", href: "/app/evaluation", label: "Evaluation" },
  { key: "m", href: "/app/models", label: "Models" },
  { key: "h", href: "/app/history", label: "History" },
  { key: "s", href: "/app/settings", label: "Settings" },
];

function typing(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

/**
 * Keyboard shortcuts for the workspace. They never fire while the reader is typing, and every
 * one of them has a visible equivalent (the sidebar, the New question button, the palette).
 */
export function Shortcuts() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const pendingG = useRef<number | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.metaKey || event.ctrlKey || event.altKey || typing(event.target)) return;
      if (event.key === "?") {
        event.preventDefault();
        setOpen((value) => !value);
        return;
      }
      if (pendingG.current !== null) {
        window.clearTimeout(pendingG.current);
        pendingG.current = null;
        const jump = JUMPS.find((j) => j.key === event.key.toLowerCase());
        if (jump) {
          event.preventDefault();
          router.push(jump.href);
        }
        return;
      }
      if (event.key === "g") {
        pendingG.current = window.setTimeout(() => (pendingG.current = null), 1200);
        return;
      }
      if (event.key === "n") {
        event.preventDefault();
        router.push("/app/ask");
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [router]);

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-[rgb(13_14_14/0.3)] backdrop-blur-[2px]" />
        <Dialog.Content className="fixed left-1/2 top-[12vh] z-50 w-[min(520px,calc(100vw-32px))] -translate-x-1/2 rounded-l border border-line bg-surface-raised p-6 shadow-float outline-none">
          <div className="mb-4 flex items-center justify-between">
            <Dialog.Title className="text-title-m">Keyboard shortcuts</Dialog.Title>
            <Dialog.Close aria-label="Close" className="rounded-pill p-2 text-muted hover:bg-surface-sunken hover:text-text">
              <X size={16} />
            </Dialog.Close>
          </div>
          <Dialog.Description className="mb-4 text-body-s text-muted">
            They work anywhere in the workspace except while you are typing.
          </Dialog.Description>
          <dl className="grid grid-cols-[auto_1fr] items-center gap-x-6 gap-y-2.5 text-body-s">
            <dt className="flex gap-1">
              <Kbd>Ctrl</Kbd>
              <Kbd>K</Kbd>
            </dt>
            <dd>Search pages, documents and facts</dd>
            <dt>
              <Kbd>N</Kbd>
            </dt>
            <dd>New question</dd>
            <dt>
              <Kbd>?</Kbd>
            </dt>
            <dd>Show this list</dd>
            {JUMPS.map((jump) => (
              <div key={jump.key} className="contents">
                <dt className="flex gap-1">
                  <Kbd>G</Kbd>
                  <Kbd>{jump.key.toUpperCase()}</Kbd>
                </dt>
                <dd>Go to {jump.label}</dd>
              </div>
            ))}
            <dt>
              <Kbd>Esc</Kbd>
            </dt>
            <dd>Close a drawer or dialog</dd>
          </dl>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
