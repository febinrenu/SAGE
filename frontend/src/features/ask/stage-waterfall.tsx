import { ms } from "@/lib/format";

const STAGES = [
  ["guard", "Safety check"],
  ["analysis", "Reading the question"],
  ["retrieval", "Finding evidence"],
  ["decision", "Deciding"],
  ["generation", "Writing"],
  ["validation", "Checking the answer"],
] as const;

/** Where the time went, stage by stage, as measured by the server. */
export function StageWaterfall({ timings, total }: { timings: Record<string, number>; total: number }) {
  const span = Math.max(total, 1);
  const values = STAGES.map(([key]) => timings[key] ?? 0);
  const starts = values.map((_, i) => values.slice(0, i).reduce((sum, v) => sum + v, 0));
  return (
    <figure className="flex flex-col gap-1.5">
      <figcaption className="sr-only">Time spent in each stage of answering</figcaption>
      {STAGES.map(([key, label], i) => {
        const value = values[i]!;
        const start = starts[i]!;
        return (
          <div key={key} className="grid grid-cols-[140px_1fr_64px] items-center gap-3 text-body-s">
            <span className="text-muted">{label}</span>
            <span className="relative h-2 rounded-pill bg-surface-sunken" aria-hidden>
              {value > 0 && (
                <span
                  className="absolute inset-y-0 rounded-pill bg-ink"
                  style={{ left: `${(start / span) * 100}%`, width: `${Math.max((value / span) * 100, 0.8)}%` }}
                />
              )}
            </span>
            <span className="text-right font-mono text-mono-s tabular">{value > 0 ? ms(value) : "–"}</span>
          </div>
        );
      })}
    </figure>
  );
}
