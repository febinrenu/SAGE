import { area, curveBasis } from "d3-shape";

/** Log of the Beta function via Stirling-accurate log-gamma (Lanczos). */
function logGamma(z: number): number {
  const g = 7;
  const c = [
    0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059,
    12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7,
  ];
  if (z < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * z)) - logGamma(1 - z);
  const x = z - 1;
  let a = c[0]!;
  const t = x + g + 0.5;
  for (let i = 1; i < g + 2; i++) a += c[i]! / (x + i);
  return 0.5 * Math.log(2 * Math.PI) + (x + 0.5) * Math.log(t) - t + Math.log(a);
}

export function betaDensity(x: number, alpha: number, beta: number): number {
  if (x <= 0 || x >= 1) return 0;
  const logB = logGamma(alpha) + logGamma(beta) - logGamma(alpha + beta);
  return Math.exp((alpha - 1) * Math.log(x) + (beta - 1) * Math.log(1 - x) - logB);
}

/**
 * The learned reliability of one document type as a probability density: where the curve
 * peaks is how often that type's claims held up; how narrow it is shows how much evidence
 * there was. Drawn from the posterior's own parameters, nothing smoothed.
 */
export function BetaCurve({ alpha, beta, width = 280, height = 72 }: { alpha: number; beta: number; width?: number; height?: number }) {
  const points = Array.from({ length: 101 }, (_, i) => {
    const x = Math.min(Math.max(i / 100, 0.002), 0.998);
    return [x, betaDensity(x, alpha, beta)] as const;
  });
  const peak = Math.max(...points.map(([, y]) => y), 1e-9);
  const shape = area<readonly [number, number]>()
    .x(([x]) => x * width)
    .y0(height)
    .y1(([, y]) => height - (y / peak) * (height - 6))
    .curve(curveBasis);
  const mean = alpha / (alpha + beta);
  return (
    <svg viewBox={`0 0 ${width} ${height + 14}`} className="h-auto w-full" aria-hidden>
      <path d={shape(points) ?? ""} fill="var(--aqua)" stroke="var(--aqua-deep)" strokeWidth={1.2} />
      <line x1={mean * width} x2={mean * width} y1={0} y2={height} stroke="var(--ink)" strokeWidth={1.4} />
      <line x1={0} x2={width} y1={height} y2={height} stroke="var(--line-strong)" />
      {[0, 0.5, 1].map((t) => (
        <text key={t} x={t * width} y={height + 12} textAnchor={t === 0 ? "start" : t === 1 ? "end" : "middle"} className="fill-[var(--graphite)] text-[9px]">
          {t}
        </text>
      ))}
    </svg>
  );
}
