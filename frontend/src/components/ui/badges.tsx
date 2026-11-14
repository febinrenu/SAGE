import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

export type Outcome = "answered" | "clarify" | "abstained" | "refused";

const outcome: Record<Outcome, { label: string; className: string }> = {
  answered: { label: "Answered", className: "bg-answered text-answered-ink" },
  clarify: { label: "Needs one detail", className: "bg-clarify text-clarify-ink" },
  abstained: { label: "Not in the documentation", className: "bg-abstained text-abstained-ink" },
  refused: { label: "Declined", className: "bg-refused text-refused-ink" },
};

export function outcomeLabel(status: string): string {
  return outcome[status as Outcome]?.label ?? status;
}

/** The outcome of a question, with a shape cue as well as a colour (never colour alone). */
export function StatusBadge({ status, className }: { status: string; className?: string }) {
  const known = outcome[status as Outcome];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-pill px-2.5 py-0.5 text-body-s font-medium",
        known?.className ?? "bg-surface-sunken text-text",
        className,
      )}
    >
      <OutcomeGlyph status={status} />
      {known?.label ?? status}
    </span>
  );
}

/** A small geometric mark per outcome: filled, split, hollow and sealed. */
export function OutcomeGlyph({ status, size = 9 }: { status: string; size?: number }) {
  const common = { width: size, height: size, viewBox: "0 0 10 10", "aria-hidden": true } as const;
  switch (status) {
    case "answered":
      return (
        <svg {...common}>
          <rect x="1" y="1" width="8" height="8" rx="1.5" fill="currentColor" />
        </svg>
      );
    case "clarify":
      return (
        <svg {...common}>
          <path d="M1 9 L5 1 L9 9 Z" fill="none" stroke="currentColor" strokeWidth="1.4" />
          <path d="M5 1 L5 9" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      );
    case "abstained":
      return (
        <svg {...common}>
          <rect x="1.5" y="1.5" width="7" height="7" rx="1.5" fill="none" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      );
    case "refused":
      return (
        <svg {...common}>
          <rect x="1" y="1" width="8" height="8" rx="1.5" fill="currentColor" />
          <path d="M3 5 H7" stroke="var(--refused)" strokeWidth="1.4" />
        </svg>
      );
    default:
      return null;
  }
}

type Tone = "neutral" | "accent" | "aqua" | "lavender" | "amber" | "ink" | "danger";

const tones: Record<Tone, string> = {
  neutral: "bg-surface-sunken text-text",
  accent: "bg-lime text-[#0d0e0e]",
  aqua: "bg-aqua text-text",
  lavender: "bg-lavender text-text",
  amber: "bg-amber text-[#0d0e0e]",
  ink: "bg-ink text-paper",
  danger: "bg-danger text-white",
};

export function Badge({
  tone = "neutral",
  children,
  className,
  title,
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-1 rounded-pill px-2 py-0.5 text-mono-s font-medium whitespace-nowrap",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

/** Mono identifiers: passage ids, request ids, fact keys. */
export function Mono({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("font-mono text-mono-s text-muted break-all", className)}>{children}</span>;
}

export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded-xs border border-line-strong bg-surface-raised px-1 font-mono text-[11px] text-muted">
      {children}
    </kbd>
  );
}
