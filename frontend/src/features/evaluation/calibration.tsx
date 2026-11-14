"use client";

import Link from "next/link";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { EmptyState, ErrorState, Skeleton, UnavailableMetric } from "@/components/ui/states";
import { MetricTile } from "@/components/viz/metrics";
import { useCalibration } from "@/lib/api/queries";
import { runLabel } from "@/lib/format";

interface Bin {
  low: number;
  high: number;
  count: number;
  confidence: number;
  accuracy: number;
}

interface Quality {
  rows: number;
  base_rate: number | null;
  ece: number | null;
  brier: number | null;
  auroc: number | null;
  bins: Bin[];
}

interface Calibration {
  dev_rows: number;
  test_rows: number;
  raw: Quality | null;
  calibrated: Quality | null;
  verdict: string;
}

function fmt(value: number | null | undefined, digits = 3) {
  return value === null || value === undefined ? <UnavailableMetric /> : value.toFixed(digits);
}

/**
 * Reliability diagram: each dot is a band of answers with similar confidence, placed at how
 * confident they were (x) and how often they were actually correct (y). Perfect calibration
 * sits on the diagonal. Dot size shows how many answers the band holds.
 */
function ReliabilityDiagram({ raw, calibrated }: { raw: Quality | null; calibrated: Quality | null }) {
  const size = 320;
  const pad = 36;
  const inner = size - pad * 2;
  const px = (v: number) => pad + v * inner;
  const py = (v: number) => size - pad - v * inner;
  const series = [
    { name: "raw score", q: raw, fill: "var(--graphite)" },
    { name: "calibrated", q: calibrated, fill: "var(--lime-deep)" },
  ].filter((s) => s.q && s.q.bins.length);
  const maxCount = Math.max(1, ...series.flatMap((s) => s.q!.bins.map((b) => b.count)));
  return (
    <figure className="flex flex-col gap-3">
      <svg viewBox={`0 0 ${size} ${size}`} className="h-auto w-full max-w-[420px]" role="img" aria-label="Reliability diagram: confidence against observed correctness">
        <rect x={pad} y={pad} width={inner} height={inner} fill="var(--surface-raised)" stroke="var(--line)" />
        <line x1={px(0)} y1={py(0)} x2={px(1)} y2={py(1)} stroke="var(--line-strong)" strokeDasharray="4 4" />
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}>
            <text x={px(t)} y={size - pad + 16} textAnchor="middle" className="fill-[var(--graphite)] text-[10px]">
              {t}
            </text>
            <text x={pad - 8} y={py(t) + 3} textAnchor="end" className="fill-[var(--graphite)] text-[10px]">
              {t}
            </text>
          </g>
        ))}
        <text x={size / 2} y={size - 4} textAnchor="middle" className="fill-[var(--graphite)] text-[10px]">
          confidence
        </text>
        <text x={10} y={size / 2} textAnchor="middle" transform={`rotate(-90 10 ${size / 2})`} className="fill-[var(--graphite)] text-[10px]">
          share correct
        </text>
        {series.map((s) => (
          <g key={s.name}>
            <polyline
              fill="none"
              stroke={s.fill}
              strokeWidth={1.5}
              points={s.q!.bins.map((b) => `${px(b.confidence)},${py(b.accuracy)}`).join(" ")}
            />
            {s.q!.bins.map((b, i) => (
              <circle key={i} cx={px(b.confidence)} cy={py(b.accuracy)} r={3 + 7 * Math.sqrt(b.count / maxCount)} fill={s.fill} fillOpacity={0.75}>
                <title>{`${s.name}: ${b.count} answers at confidence ${b.confidence.toFixed(2)}, ${Math.round(b.accuracy * 100)}% correct`}</title>
              </circle>
            ))}
          </g>
        ))}
      </svg>
      <figcaption className="flex gap-5 text-body-s text-muted">
        {series.map((s) => (
          <span key={s.name} className="flex items-center gap-1.5">
            <span className="size-2.5 rounded-pill" style={{ background: s.fill }} aria-hidden /> {s.name}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}

export function CalibrationView({ runId }: { runId: string }) {
  const calibration = useCalibration(runId);
  const label = runLabel(runId);

  return (
    <PageBody>
      <PageHeader
        title="Does the confidence signal mean anything?"
        description="Each answer carries a confidence score. Here it is tested: fitted on the dev split, judged on the held-out test split. A useful score separates right answers from wrong ones (AUROC) and matches how often they are right (ECE, Brier)."
        meta={<Link href={`/app/evaluation/${runId}`} className="text-body-s underline underline-offset-4">{`Back to the ${label.profile || ""} run, ${label.when}`}</Link>}
      />
      {calibration.isPending && <Skeleton className="mt-8 h-80 w-full" />}
      {calibration.isError && <ErrorState error={calibration.error} onRetry={() => calibration.refetch()} className="mt-8" />}
      {calibration.data && !calibration.data.calibration && (
        <EmptyState title="This run has no calibration analysis" className="mt-8">
          The analysis needs a run over both splits; run the harness&apos;s calibrate command on it to add one.
        </EmptyState>
      )}
      {calibration.data?.calibration ? (() => {
        const c = calibration.data.calibration as unknown as Calibration;
        return (
          <>
            {c.verdict && <p className="mt-8 rounded-l bg-ink p-5 text-statement text-paper text-balance">{c.verdict}</p>}
            <div className="mt-6 grid gap-3 md:grid-cols-3">
              <MetricTile label="AUROC (higher is better)" definition="How well the score ranks correct answers above incorrect ones. 0.5 is chance." value={<span>{fmt(c.raw?.auroc)}</span>} hint={c.calibrated ? <>calibrated: {fmt(c.calibrated.auroc)}</> : undefined} tone="lime" />
              <MetricTile label="ECE (lower is better)" definition="Average gap between stated confidence and observed accuracy across bands." value={<span>{fmt(c.raw?.ece)}</span>} hint={c.calibrated ? <>calibrated: {fmt(c.calibrated.ece)}</> : undefined} />
              <MetricTile label="Brier (lower is better)" definition="Mean squared error between the confidence and the 0/1 outcome." value={<span>{fmt(c.raw?.brier)}</span>} hint={c.calibrated ? <>calibrated: {fmt(c.calibrated.brier)}</> : undefined} />
            </div>
            <Section title="Reliability diagram" description={`Test split: ${c.test_rows} answers; calibrator fitted on ${c.dev_rows} dev answers.`}>
              <ReliabilityDiagram raw={c.raw} calibrated={c.calibrated} />
            </Section>
          </>
        );
      })() : null}
    </PageBody>
  );
}
