import { Tooltip } from "@/components/ui/overlay";
import { cn } from "@/lib/cn";

/** Mean and spread of a Beta(alpha, beta) posterior, for display. */
export function betaSummary(alpha: number, beta: number): { mean: number; low: number; high: number } {
  const total = alpha + beta;
  const mean = alpha / total;
  const sd = Math.sqrt((alpha * beta) / (total * total * (total + 1)));
  return { mean, low: Math.max(0, mean - 2 * sd), high: Math.min(1, mean + 2 * sd) };
}

/**
 * Learned reliability as a dot on a 0-1 track with its uncertainty band: a document judged on
 * many claims gets a narrow band, one judged on few gets a wide one.
 */
export function ReliabilityGlyph({ alpha, beta, className }: { alpha: number; beta: number; className?: string }) {
  const { mean, low, high } = betaSummary(alpha, beta);
  const evidence = Math.round(alpha + beta - 2);
  return (
    <Tooltip
      content={
        <span>
          Reliability {mean.toFixed(2)} (Beta {alpha.toFixed(0)}, {beta.toFixed(0)}).{" "}
          {evidence > 0 ? `Judged on ${evidence} claim${evidence === 1 ? "" : "s"}.` : "No claim could be judged yet; this is the prior."}
        </span>
      }
    >
      <span className={cn("inline-flex items-center gap-2", className)}>
        <span className="relative h-3 w-20" aria-hidden>
          <span className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-line-strong" />
          <span className="absolute top-1/2 h-1.5 -translate-y-1/2 rounded-pill bg-aqua-deep/40" style={{ left: `${low * 100}%`, width: `${(high - low) * 100}%` }} />
          <span className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-pill bg-ink" style={{ left: `${mean * 100}%` }} />
        </span>
        <span className="font-mono text-mono-s tabular">{mean.toFixed(2)}</span>
        <span className="sr-only">reliability {mean.toFixed(2)}</span>
      </span>
    </Tooltip>
  );
}

/** How much of a document later changes contradicted (0 = none). */
export function StalenessBar({ value }: { value: number }) {
  const level = value >= 0.5 ? "stale" : value > 0 ? "partly" : "current";
  return (
    <span className="inline-flex items-center gap-2" title={`Staleness ${value.toFixed(2)}`}>
      <span className="relative h-1.5 w-14 overflow-hidden rounded-pill bg-surface-sunken" aria-hidden>
        <span className={cn("absolute inset-y-0 left-0 rounded-pill", value >= 0.5 ? "bg-amber" : "bg-graphite/60")} style={{ width: `${value * 100}%` }} />
      </span>
      <span className="text-body-s text-muted">{level === "stale" ? "out of date" : level === "partly" ? "partly" : "current"}</span>
    </span>
  );
}
