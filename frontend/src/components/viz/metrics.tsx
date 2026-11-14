import type { ReactNode } from "react";

import { Tooltip } from "@/components/ui/overlay";
import { cn } from "@/lib/cn";
import { number as formatNumber } from "@/lib/format";

/** One number with its label and, when it helps, how it was measured. */
export function MetricTile({
  label,
  value,
  hint,
  definition,
  tone = "plain",
  className,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  definition?: string;
  tone?: "plain" | "aqua" | "lime" | "ink" | "lavender" | "amber";
  className?: string;
}) {
  const tones = {
    plain: "plate",
    aqua: "bg-aqua",
    lime: "bg-lime text-[#0d0e0e]",
    ink: "bg-ink text-paper",
    lavender: "bg-lavender",
    amber: "bg-amber/70 text-[#0d0e0e]",
  } as const;
  const labelNode = (
    <span className={cn("text-body-s", tone === "ink" ? "text-paper/70" : tone === "lime" ? "text-[#0d0e0e]/70" : "text-muted")}>
      {label}
    </span>
  );
  return (
    <div className={cn("flex flex-col justify-between gap-3 rounded-l p-5", tones[tone], className)}>
      {definition ? (
        <Tooltip content={definition}>
          <span className="cursor-help self-start underline decoration-dotted underline-offset-4">{labelNode}</span>
        </Tooltip>
      ) : (
        labelNode
      )}
      <span className="text-[clamp(1.75rem,3vw,2.5rem)] leading-none font-medium tracking-[-0.03em] tabular">{value}</span>
      {hint && (
        <span className={cn("text-body-s", tone === "ink" ? "text-paper/70" : tone === "lime" ? "text-[#0d0e0e]/70" : "text-muted")}>
          {hint}
        </span>
      )}
    </div>
  );
}

/** Horizontal bars with the value printed, so no reading off an axis is needed. */
export function BarList({
  rows,
  format = formatNumber,
  label,
  highlight,
}: {
  rows: { key: string; label: ReactNode; value: number; note?: string }[];
  format?: (value: number) => string;
  label: string;
  highlight?: (key: string) => boolean;
}) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <ul aria-label={label} className="flex flex-col gap-2">
      {rows.map((row) => (
        <li key={row.key} className="grid grid-cols-[minmax(0,180px)_1fr_auto] items-center gap-3 text-body-s">
          <span className="truncate" title={row.note}>
            {row.label}
          </span>
          <span className="relative h-2.5 overflow-hidden rounded-pill" aria-hidden>
            <span
              className={cn("absolute inset-y-0 left-0 rounded-pill", highlight?.(row.key) ? "bg-lime-deep" : "bg-ink/80")}
              style={{ width: `${(row.value / max) * 100}%` }}
            />
          </span>
          <span className="font-mono text-mono-s tabular">{format(row.value)}</span>
        </li>
      ))}
    </ul>
  );
}

const SEGMENT_TONES = [
  "bg-lime-deep",
  "bg-ink",
  "bg-aqua-deep",
  "bg-lavender-deep",
  "bg-amber",
  "bg-graphite",
  "bg-danger",
  "bg-charcoal/50",
];

/** A single bar split into its parts, with a legend that carries the numbers. */
export function StackedBar({
  parts,
  label,
}: {
  parts: { key: string; label: string; value: number; note?: string }[];
  label: string;
}) {
  const total = parts.reduce((sum, p) => sum + p.value, 0) || 1;
  return (
    <figure className="flex flex-col gap-3">
      <figcaption className="sr-only">{label}</figcaption>
      <div className="flex h-4 w-full overflow-hidden rounded-pill" aria-hidden>
        {parts.map((part, i) => (
          <span
            key={part.key}
            className={cn("h-full border-r border-surface last:border-r-0", SEGMENT_TONES[i % SEGMENT_TONES.length])}
            style={{ width: `${(part.value / total) * 100}%` }}
          />
        ))}
      </div>
      <ul className="grid gap-x-6 gap-y-1.5 text-body-s sm:grid-cols-2">
        {parts.map((part, i) => (
          <li key={part.key} className="flex items-center gap-2" title={part.note}>
            <span aria-hidden className={cn("size-2.5 shrink-0 rounded-xs", SEGMENT_TONES[i % SEGMENT_TONES.length])} />
            <span className="flex-1 truncate">{part.label}</span>
            <span className="font-mono text-mono-s tabular text-muted">
              {formatNumber(part.value)} <span className="text-muted/70">({Math.round((part.value / total) * 100)}%)</span>
            </span>
          </li>
        ))}
      </ul>
    </figure>
  );
}

/** Small daily columns (questions per day), with values in the accessible label. */
export function DayColumns({ days, label }: { days: { date: string; total: number }[]; label: string }) {
  const max = Math.max(...days.map((d) => d.total), 1);
  return (
    <figure aria-label={label} className="flex h-24 items-end gap-1.5">
      {days.map((day) => (
        <div key={day.date} className="flex flex-1 flex-col items-center gap-1" title={`${day.date}: ${day.total}`}>
          <span className="w-full rounded-t-xs bg-ink/85" style={{ height: `${Math.max((day.total / max) * 80, 2)}px` }} />
          <span className="font-mono text-[10px] text-muted">{day.date.slice(5)}</span>
        </div>
      ))}
    </figure>
  );
}
