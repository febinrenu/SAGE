/**
 * Where every glass plate (one per document, conceptually) sits in each chapter, and how it looks:
 * frosted when superseded, split when it disagrees, glowing when it is evidence for an answer.
 * The scene blends between neighbouring formations as the reader scrolls. Everything stands on
 * a studio floor at FLOOR_Y, which catches the plates' shadows and the light they pass.
 */

export const FLOOR_Y = -4.2;
/** Thickness of a plate in world units (the geometry is built to match). */
export const PLATE_THICKNESS = 0.055;

export interface PlateState {
  x: number;
  y: number;
  z: number;
  rotY: number;
  tilt: number;
  roll: number;
  scale: number;
  frost: number;
  split: number;
  glow: number;
  alpha: number;
  /** How much the plate turns with time (the hero sculpture slowly revolves). */
  spin: number;
}

export const STATE_KEYS = ["x", "y", "z", "rotY", "tilt", "roll", "scale", "frost", "split", "glow", "alpha", "spin"] as const;

/** Values from the latest evaluation, 0..1, drawn as glass columns in the "measured" chapter. */
export interface Measures {
  statusAccuracy: number | null;
  answerCorrectness: number | null;
  consistency: number | null;
  overRefusal: number | null;
}

/** Deterministic pseudo-random numbers, so the scene is the same on every visit. */
function rand(i: number, salt: number): number {
  const x = Math.sin(i * 12.9898 + salt * 78.233) * 43758.5453;
  return x - Math.floor(x);
}

function plate(partial: Partial<PlateState>): PlateState {
  return { x: 0, y: 0, z: 0, rotY: 0, tilt: 0, roll: 0, scale: 1, frost: 0, split: 0, glow: 0, alpha: 1, spin: 0, ...partial };
}

/** A plate lying on the floor, scattered over an area: the "rest" position for unused plates. */
function resting(i: number, cx: number, cz: number, spreadX: number, spreadZ: number, alpha = 0.55): PlateState {
  return plate({
    x: cx + (rand(i, 21) - 0.5) * spreadX,
    y: FLOOR_Y + PLATE_THICKNESS / 2 + rand(i, 22) * 0.02,
    z: cz + (rand(i, 23) - 0.5) * spreadZ,
    rotY: rand(i, 24) * Math.PI,
    scale: 0.7 + rand(i, 25) * 0.25,
    alpha,
  });
}

export function buildFormations(count: number, strata: number, measures: Measures | null): PlateState[][] {
  const layers = Math.max(3, Math.min(strata, 7));
  const ids = Array.from({ length: count }, (_, i) => i);
  const layerOf = (i: number) => Math.floor(rand(i, 3) * layers);
  // The newest stratum is the top one; older strata hold the pages a later change superseded.
  const superseded = (i: number) => layerOf(i) < layers - 1 && rand(i, 9) < 0.42;
  const cracked = Math.floor(count * 0.42);
  const towerTop = 3.0;
  const towerBottom = FLOOR_Y + 0.1;
  const step = (towerTop - towerBottom) / count;

  // 0. Arrival: a twisting monolith of glass pages, slowly revolving, standing among the rest of
  // the knowledge base scattered on the floor.
  const towerCount = Math.min(count, 56);
  const heroStep = (towerTop + 0.6 - towerBottom) / towerCount;
  const arrival = ids.map((i) =>
    i < towerCount
      ? plate({
          x: 4.7,
          y: towerBottom + i * heroStep,
          z: -1.6,
          rotY: (i / towerCount) * Math.PI * 1.6,
          scale: 1.15,
          spin: 1,
        })
      : resting(i, 6.2, -4.2, 10, 7, 0.75),
  );

  // 1. Problem: the tower straightens; one page slides out, frosted and split: a stale value.
  const problem = ids.map((i) => {
    const gap = i === cracked ? 0 : i > cracked ? 0.18 : -0.18;
    return plate({
      x: i === cracked ? 6.7 : 5.0,
      y: towerBottom + i * step + gap + (i === cracked ? 0.6 : 0),
      z: i === cracked ? -0.4 : -1.8,
      rotY: i === cracked ? -0.35 : 0.55,
      tilt: i === cracked ? 1.25 : 0,
      roll: i === cracked ? -0.12 : 0,
      scale: i === cracked ? 1.35 : 1.08,
      frost: i === cracked ? 1 : 0,
      split: i === cracked ? 1 : 0,
    });
  });

  // 2. Time: shelves by year. Pages on each shelf lie in a neat grid; superseded ones frost.
  const perLayer = new Array(layers).fill(0);
  const slot = ids.map((i) => perLayer[layerOf(i)]++);
  const time = ids.map((i) => {
    const layer = layerOf(i);
    const s = slot[i]!;
    const col = s % 5;
    const row = Math.floor(s / 5) % 4;
    return plate({
      x: 3.4 + col * 1.0 + (row % 2) * 0.35,
      y: FLOOR_Y + 0.6 + layer * ((towerTop - FLOOR_Y - 0.4) / layers),
      z: -0.6 - row * 0.85,
      rotY: 0.02,
      scale: 0.62,
      frost: superseded(i) ? 1 : 0,
      glow: layer === layers - 1 ? 0.35 : 0,
    });
  });

  // 3. Conflict: two standing panes split the light; a resolved pair has converged below them.
  const conflict = ids.map((i) => {
    if (i === 0 || i === 1) {
      return plate({ x: 4.6 + (i === 0 ? -1.05 : 1.05), y: -0.6, z: -1.6, tilt: Math.PI / 2, rotY: i === 0 ? 0.42 : -0.42, scale: 2.1, split: 1, glow: 0.05 });
    }
    if (i === 2 || i === 3) {
      return plate({ x: 7.4 + (i === 2 ? -0.06 : 0.06), y: FLOOR_Y + 0.9, z: -0.6, tilt: Math.PI / 2, rotY: 0.12, scale: 1.0, glow: 0.55 });
    }
    return resting(i, 5.5, -7.5, 12, 4, 0.4);
  });

  // 4. Retrieval: an arc of standing pages; the beam picks the evidence, current and contradicting.
  const caught = (i: number) => rand(i, 11) < 0.16;
  const retrieval = ids.map((i) => {
    const a = -1.35 + (i / count) * 1.95;
    const ring = i % 2;
    const radius = 3.9 + ring * 1.0;
    const lifted = caught(i);
    return plate({
      x: -1.6 + Math.sin(a) * radius,
      y: FLOOR_Y + 0.75 + (lifted ? 1.6 : 0) + ring * 0.05,
      z: -3.4 - Math.cos(a) * radius * 0.55 + (lifted ? 1.2 : 0),
      rotY: -a,
      tilt: Math.PI / 2,
      scale: 0.75,
      frost: lifted && rand(i, 12) < 0.35 ? 1 : superseded(i) ? 0.5 : 0,
      glow: lifted ? 1 : 0,
      alpha: lifted ? 1 : 0.6,
    });
  });

  // 5. Decision: four small sculptures on the floor, one per outcome.
  const groupSize = Math.max(6, Math.floor(count / 6));
  const decision = ids.map((i) => {
    const group = Math.floor(i / groupSize);
    const k = i % groupSize;
    const cx = [-2.6, 0.3, 3.2, 6.0][group] ?? 0;
    const base = FLOOR_Y + 0.08;
    if (group === 0) {
      // Answered: an aligned stack the light passes straight through.
      return plate({ x: cx, y: base + k * 0.11, z: -1.5, rotY: 0.5, scale: 0.8, glow: 0.85 });
    }
    if (group === 1) {
      // Clarify: the same stack, split into two halves.
      const half = k % 2;
      return plate({ x: cx + (half ? 0.48 : -0.48), y: base + Math.floor(k / 2) * 0.2, z: -1.5, rotY: 0.5, scale: 0.55, split: 0.6 });
    }
    if (group === 2) {
      // Abstained: a ring of pages around an empty centre, the honest blank.
      const a = (k / groupSize) * Math.PI * 2;
      return plate({ x: cx + Math.cos(a) * 0.9, y: base + 0.45, z: -1.5 + Math.sin(a) * 0.9, rotY: -a + Math.PI / 2, tilt: Math.PI / 2, scale: 0.42, alpha: 0.8 });
    }
    if (group === 3) {
      // Refused: a sealed, frosted block.
      return plate({ x: cx, y: base + k * 0.06, z: -1.5, rotY: 0.5, scale: 0.72, frost: 1 });
    }
    return resting(i, 1.8, -8.0, 16, 3, 0.3);
  });

  // 6. Citations: pages fan like cards behind the example answer.
  const citations = ids.map((i) => {
    if (i < 9) {
      const a = (i - 4) * 0.13;
      return plate({ x: 4.0 + Math.sin(a) * 3.2, y: -0.4 + Math.cos(a) * 0.4, z: -3.2, rotY: -a * 0.6, tilt: Math.PI / 2, roll: a, scale: 1.25, glow: i === 4 ? 0.7 : 0, alpha: 0.7 });
    }
    return resting(i, 2.0, -4.0, 14, 8, 0.35);
  });

  // 7. Try it: an orbit around the beam's axis; the live demo pulls it into line.
  const tryIt = ids.map((i) => {
    const a = (i / count) * Math.PI * 2;
    return plate({
      x: 3.8 + Math.cos(a) * 3.6,
      y: -0.1 + Math.sin(a) * 2.8,
      z: -3.0 + Math.sin(a * 2) * 0.5,
      rotY: a,
      tilt: 0.5,
      scale: 0.62,
      alpha: 0.85,
      spin: 0.35,
    });
  });

  // 8. Measured: the latest evaluation as glass columns rising from the floor.
  const values = measures
    ? [measures.statusAccuracy, measures.answerCorrectness, measures.consistency, measures.overRefusal === null ? null : 1 - measures.overRefusal]
    : [null, null, null, null];
  const perColumn = Math.max(6, Math.floor((count * 0.8) / 4));
  const measured = ids.map((i) => {
    const column = Math.floor(i / perColumn);
    const k = i % perColumn;
    const value = values[column];
    if (column < 4 && value !== null && value !== undefined && k < Math.round(value * perColumn)) {
      return plate({
        x: -4.4 + column * 4.05,
        y: FLOOR_Y + 0.05 + k * (4.4 / perColumn),
        z: -4.6,
        rotY: 0.25,
        scale: 0.78,
        glow: column === 0 ? 0.7 : 0.12,
      });
    }
    return resting(i, 2.4, -6.5, 14, 4, 0.3);
  });

  // 9. Close: everything compresses into a single clear plate that frames the call to action.
  const close = ids.map((i) =>
    plate({
      x: 0,
      y: -0.3 + (i / count) * 0.1,
      z: -0.8,
      tilt: Math.PI / 2 - 0.12,
      scale: 3.4,
      alpha: i === count - 1 ? 1 : 0.06,
      glow: i === count - 1 ? 0.35 : 0,
    }),
  );

  return [arrival, problem, time, conflict, retrieval, decision, citations, tryIt, measured, close];
}

/** Each chapter also sets the camera, the filament, the spotlight and the overall disagreement. */
export const CHAPTER_LOOK = [
  { cam: [-0.4, 1.1, 9.8], look: [1.7, -0.7, -1.6], filament: 0, beam: 0, aberration: 0.1 },
  { cam: [0.2, 0.5, 9.0], look: [2.0, -0.6, -1.5], filament: 0, beam: 0, aberration: 0.3 },
  { cam: [0.0, 1.8, 10.0], look: [2.2, -0.8, -2.0], filament: 1, beam: 0, aberration: 0.1 },
  { cam: [0.4, 0.6, 8.6], look: [2.4, -0.8, -1.5], filament: 0.25, beam: 0, aberration: 1 },
  { cam: [0.6, 1.2, 9.6], look: [0.6, -1.2, -2.6], filament: 0, beam: 1, aberration: 0.2 },
  { cam: [0.6, 0.8, 9.6], look: [1.0, 0.1, -1.5], filament: 0, beam: 0, aberration: 0.1 },
  { cam: [0.0, 0.4, 10.0], look: [2.2, -0.6, -2.5], filament: 0, beam: 0, aberration: 0.05 },
  { cam: [0.6, 0.4, 9.2], look: [2.4, -0.4, -2.2], filament: 0, beam: 0.35, aberration: 0.15 },
  { cam: [1.6, 1.6, 11.4], look: [1.8, -1.4, -3.6], filament: 0, beam: 0, aberration: 0.05 },
  { cam: [0.0, 0.5, 8.4], look: [0.0, -0.4, -1.0], filament: 0, beam: 0, aberration: 0.05 },
] as const;
