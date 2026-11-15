/**
 * Where every plate (one per document, conceptually) sits in each chapter, and how it looks:
 * frosted when superseded, split when it disagrees, glowing when it is evidence for an answer.
 * The scene blends between neighbouring formations as the reader scrolls.
 */

export interface PlateState {
  x: number;
  y: number;
  z: number;
  rotY: number;
  tilt: number;
  scale: number;
  frost: number;
  split: number;
  glow: number;
  alpha: number;
}

/** Deterministic pseudo-random numbers, so the scene is the same on every visit. */
function rand(i: number, salt: number): number {
  const x = Math.sin(i * 12.9898 + salt * 78.233) * 43758.5453;
  return x - Math.floor(x);
}

function base(i: number): PlateState {
  return { x: 0, y: 0, z: 0, rotY: 0, tilt: 0, scale: 1, frost: 0, split: 0, glow: 0, alpha: 1 + 0 * i };
}

export function buildFormations(count: number, strata: number): PlateState[][] {
  const layers = Math.max(3, Math.min(strata, 7));
  const plates = Array.from({ length: count }, (_, i) => i);
  const layerOf = (i: number) => Math.floor(rand(i, 3) * layers);
  // The newest stratum is the top one; older strata hold the pages a later change superseded.
  const supersededIn = (i: number) => layerOf(i) < layers - 1 && rand(i, 9) < 0.42;
  const cracked = Math.floor(count * 0.55);

  const haze = plates.map((i) => ({
    ...base(i),
    x: 3.4 + (rand(i, 1) - 0.5) * 8.5,
    y: (rand(i, 2) - 0.5) * 6.2,
    z: -1 - rand(i, 4) * 5,
    rotY: rand(i, 5) * Math.PI,
    tilt: (rand(i, 6) - 0.5) * 0.9,
    scale: 0.65 + rand(i, 7) * 0.45,
    alpha: 0.6,
  }));

  const tower = plates.map((i) => ({
    ...base(i),
    x: 2.6 + (rand(i, 1) - 0.5) * 0.25,
    y: -3.1 + (i / count) * 6.4,
    z: -1 + (rand(i, 4) - 0.5) * 0.2,
    rotY: 0.35 + (rand(i, 5) - 0.5) * 0.12,
    tilt: 0.02,
    scale: 0.95,
    frost: i === cracked ? 1 : 0,
    split: i === cracked ? 1 : 0,
    glow: 0,
  }));

  const time = plates.map((i) => {
    const layer = layerOf(i);
    return {
      ...base(i),
      x: 3.6 + (rand(i, 1) - 0.5) * 5.2,
      y: -2.3 + layer * (4.8 / (layers - 1)),
      z: -1 - rand(i, 4) * 2.4,
      rotY: (rand(i, 5) - 0.5) * 0.35,
      tilt: 0.16,
      scale: 0.72,
      frost: supersededIn(i) ? 1 : 0,
      glow: layer === layers - 1 ? 0.25 : 0,
    };
  });

  const pairA = [0, 1];
  const pairB = [2, 3];
  const conflict = plates.map((i) => {
    if (pairA.includes(i)) {
      return { ...base(i), x: 4.2 + (i === 0 ? -0.95 : 0.95), y: 1.1, z: -1.2, rotY: i === 0 ? 0.5 : -0.5, tilt: 0.25, scale: 1.05, split: 1, glow: 0.05 };
    }
    if (pairB.includes(i)) {
      return { ...base(i), x: 4.2 + (i === 2 ? -0.12 : 0.12), y: -1.0, z: -1.2, rotY: 0.2, tilt: 0.2, scale: 1.05, split: 0.1, glow: 0.45 };
    }
    return {
      ...base(i),
      x: 4.6 + (rand(i, 1) - 0.5) * 8,
      y: -3.9 - rand(i, 2) * 0.6,
      z: -4 - rand(i, 4) * 5,
      rotY: rand(i, 5) * Math.PI,
      tilt: 0.02,
      scale: 0.65,
      frost: supersededIn(i) ? 1 : 0,
      alpha: 0.3,
    };
  });

  const retrieval = plates.map((i) => {
    const caught = rand(i, 11) < 0.16;
    const x = (rand(i, 1) - 0.5) * 11 + 1.5;
    const y = (rand(i, 2) - 0.5) * 5;
    return {
      ...base(i),
      x,
      y: caught ? y * 0.35 : y,
      z: -rand(i, 4) * 3.5,
      rotY: Math.PI / 2 + (rand(i, 5) - 0.5) * 0.4,
      tilt: 0.1,
      scale: 0.8,
      frost: caught && rand(i, 12) < 0.35 ? 1 : supersededIn(i) ? 0.6 : 0,
      glow: caught ? 1 : 0,
      alpha: caught ? 1 : 0.55,
    };
  });

  const decision = plates.map((i) => {
    const group = i % 4;
    const cx = [-3.6, -1.2, 1.2, 3.6][group]!;
    return {
      ...base(i),
      x: cx + (rand(i, 1) - 0.5) * 1.6,
      y: (rand(i, 2) - 0.5) * 3 - 3.4,
      z: -3 - rand(i, 4) * 2,
      rotY: rand(i, 5) * 0.8,
      tilt: 0.05,
      scale: 0.7,
      glow: group === 0 ? 0.8 : 0,
      split: group === 1 ? 0.8 : 0,
      frost: group === 3 ? 0.9 : 0,
      alpha: group === 2 ? 0.25 : 0.7,
    };
  });

  const citations = plates.map((i) => ({
    ...base(i),
    x: (rand(i, 1) - 0.5) * 16,
    y: (rand(i, 2) - 0.5) * 8,
    z: -6 - rand(i, 4) * 4,
    rotY: rand(i, 5) * Math.PI,
    tilt: 0.3,
    scale: 0.8,
    alpha: 0.35,
  }));

  const tryIt = plates.map((i) => ({
    ...base(i),
    x: 2.8 + Math.cos((i / count) * Math.PI * 2) * (1.6 + rand(i, 1) * 1.8),
    y: Math.sin((i / count) * Math.PI * 2) * (1.6 + rand(i, 2) * 1.6),
    z: -2 - rand(i, 4) * 2,
    rotY: (i / count) * Math.PI * 2,
    tilt: 0.3,
    scale: 0.75,
    alpha: 0.7,
  }));

  const measured = plates.map((i) => {
    const col = i % 12;
    const row = Math.floor(i / 12);
    return {
      ...base(i),
      x: -1 + col * 0.95,
      y: 3.2 - row * 0.7,
      z: -8,
      rotY: 0,
      tilt: Math.PI / 2 - 0.25,
      scale: 0.45,
      glow: rand(i, 13) < 0.1 ? 0.5 : 0,
      alpha: 0.18,
    };
  });

  const close = plates.map((i) => ({
    ...base(i),
    x: 0,
    y: -0.4 + (i / count) * 0.12,
    z: -0.5,
    rotY: 0,
    tilt: Math.PI / 2 - 0.08,
    scale: 3.2,
    alpha: i === count - 1 ? 1 : 0.08,
    glow: i === count - 1 ? 0.5 : 0,
  }));

  return [haze, tower, time, conflict, retrieval, decision, citations, tryIt, measured, close];
}

/** Each formation also sets the camera and the presence of the filament and the beam. */
export const CHAPTER_LOOK = [
  { cam: [0, 0.4, 9], filament: 0, beam: 0, aberration: 0.15 },
  { cam: [1.2, 0.2, 8.5], filament: 0, beam: 0, aberration: 0.35 },
  { cam: [0.8, 1.1, 9.5], filament: 1, beam: 0, aberration: 0.15 },
  { cam: [0.6, 0.3, 7.6], filament: 0.35, beam: 0, aberration: 1 },
  { cam: [0.4, 0.2, 8.6], filament: 0, beam: 1, aberration: 0.25 },
  { cam: [0, -0.4, 9.5], filament: 0, beam: 0, aberration: 0.1 },
  { cam: [0, 0, 10], filament: 0, beam: 0, aberration: 0.05 },
  { cam: [1.2, 0, 8.8], filament: 0, beam: 0.25, aberration: 0.15 },
  { cam: [0, 0, 10], filament: 0, beam: 0, aberration: 0.05 },
  { cam: [0, 0.6, 8], filament: 0, beam: 0, aberration: 0.1 },
] as const;
