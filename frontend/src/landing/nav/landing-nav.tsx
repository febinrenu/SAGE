"use client";

import { ListBullets, Moon, Pause, Play, Sun, X } from "@phosphor-icons/react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { Wordmark } from "@/components/shell/wordmark";
import { cn } from "@/lib/cn";

import { CHAPTERS } from "../chapters";

export function TopBar({
  paused,
  onTogglePause,
  theme,
  onToggleTheme,
  progressRef,
}: {
  paused: boolean;
  onTogglePause: () => void;
  theme: "light" | "dark";
  onToggleTheme: () => void;
  progressRef: React.RefObject<HTMLDivElement | null>;
}) {
  const next = theme === "dark" ? "light" : "dark";
  return (
    <header className="fixed inset-x-0 top-0 z-30 flex h-16 items-center justify-between gap-3 px-5 md:px-8">
      <Link href="/" className="rounded-pill text-text" aria-label="Back to the top">
        <Wordmark size={24} />
      </Link>
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={onToggleTheme}
          aria-label={`Switch to the ${next} theme`}
          title={`Switch to the ${next} theme`}
          className="group relative inline-flex size-10 items-center justify-center overflow-hidden rounded-pill border border-line-strong bg-surface/70 backdrop-blur transition-colors hover:bg-surface-raised"
        >
          <Sun
            size={16}
            weight="bold"
            className={cn("absolute transition-[transform,opacity] duration-300", theme === "dark" ? "-translate-y-6 rotate-90 opacity-0" : "translate-y-0 opacity-100")}
          />
          <Moon
            size={16}
            weight="fill"
            className={cn("absolute transition-[transform,opacity] duration-300", theme === "dark" ? "translate-y-0 opacity-100" : "translate-y-6 -rotate-90 opacity-0")}
          />
        </button>
        <button
          type="button"
          onClick={onTogglePause}
          aria-pressed={paused}
          className="inline-flex h-10 items-center gap-2 rounded-pill border border-line-strong bg-surface/70 px-4 text-body-s backdrop-blur transition-colors hover:bg-surface-raised"
        >
          {paused ? <Play size={14} weight="fill" /> : <Pause size={14} weight="fill" />}
          <span className="hidden sm:inline">{paused ? "Play motion" : "Pause motion"}</span>
          <span className="sr-only sm:hidden">{paused ? "Play motion" : "Pause motion"}</span>
        </button>
        <Link href="/app" className="inline-flex h-10 items-center rounded-pill bg-ink px-5 text-body-s font-medium text-paper transition-transform hover:-translate-y-0.5">
          Open the workspace
        </Link>
      </div>
      <div className="absolute inset-x-0 bottom-0 h-0.5 bg-transparent lg:hidden" aria-hidden>
        <div ref={progressRef} className="h-full origin-left scale-x-0 bg-lime-deep" />
      </div>
    </header>
  );
}

/** The evidence index: one tick per chapter; the active tick extends and names its chapter. */
export function IndexRail({ active }: { active: number }) {
  return (
    <nav aria-label="Chapters" className="fixed left-6 top-1/2 z-20 hidden -translate-y-1/2 lg:block">
      <ol className="flex flex-col gap-2.5">
        {CHAPTERS.map((chapter, i) => (
          <li key={chapter.id}>
            <a
              href={`#${chapter.id}`}
              aria-current={active === i ? "true" : undefined}
              className="group flex items-center gap-2 py-0.5 text-mono-s"
            >
              <span
                className={cn(
                  "h-px transition-[width,background-color] duration-300",
                  active === i ? "w-8 bg-text" : "w-3 bg-line-strong group-hover:w-5 group-hover:bg-muted",
                )}
              />
              <span className={cn("font-mono tabular transition-colors", active === i ? "text-text" : "text-muted/80")}>
                {String(i + 1).padStart(2, "0")}
              </span>
              <span className={cn("font-mono transition-opacity", active === i ? "text-text opacity-100" : "text-muted opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100")}>
                {chapter.name}
              </span>
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

/** Mobile and tablet: a button that opens a full-screen chapter index. */
export function ChapterSheet({ active }: { active: number }) {
  const [open, setOpen] = useState(false);
  const closeRef = useRef<HTMLButtonElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  function close() {
    setOpen(false);
    triggerRef.current?.focus();
  }

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        onClick={() => setOpen(true)}
        className="fixed bottom-5 left-1/2 z-30 inline-flex h-12 -translate-x-1/2 items-center gap-2 rounded-pill bg-ink px-5 text-body-s text-paper shadow-float lg:hidden"
        aria-haspopup="dialog"
      >
        <ListBullets size={16} /> Chapters
        <span className="font-mono text-mono-s text-paper/60">{CHAPTERS[active]?.name}</span>
      </button>
      {open && (
        <div role="dialog" aria-modal="true" aria-label="Chapters" className="fixed inset-0 z-50 flex flex-col bg-surface px-6 py-6 lg:hidden">
          <div className="flex items-center justify-between">
            <span className="text-body-s text-muted">Chapters</span>
            <button ref={closeRef} type="button" onClick={close} aria-label="Close the chapter index" className="rounded-pill p-3 hover:bg-surface-sunken">
              <X size={20} />
            </button>
          </div>
          <ol className="mt-6 flex flex-1 flex-col justify-center gap-1">
            {CHAPTERS.map((chapter, i) => (
              <li key={chapter.id}>
                <a
                  href={`#${chapter.id}`}
                  onClick={() => setOpen(false)}
                  aria-current={active === i ? "true" : undefined}
                  className={cn("flex items-baseline gap-4 py-2 text-display-l", active === i ? "text-text" : "text-muted")}
                >
                  <span className="w-8 font-mono text-mono-s">{i + 1}</span>
                  {chapter.name}
                </a>
              </li>
            ))}
          </ol>
        </div>
      )}
    </>
  );
}
