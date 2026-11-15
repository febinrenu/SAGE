/**
 * Mutable state shared between the DOM chapters and the WebGL scene. It is written by scroll
 * and pointer handlers and read inside the render loop, so scrolling never re-renders React.
 */
export const stage = {
  /** Continuous chapter position: 2.5 means halfway from chapter 2 to chapter 3. */
  progress: 0,
  /** 0..1: how far the plates have aligned toward the live demo's beam (tied to request state). */
  demo: 0,
  /** Target for `demo`, set by the live demo: 1 while a question is in flight. */
  demoTarget: 0,
  /** Pointer position in -1..1, for the refraction parallax on desktop. */
  pointerX: 0,
  pointerY: 0,
  /** True while motion is paused (WCAG 2.2.2) or reduced. */
  paused: false,
  /** Asks the scene for one frame; set by the scene, used while the render loop is paused. */
  invalidate: null as null | (() => void),
};

export type Tier = "high" | "medium" | "low" | "static";

/** Pick a starting quality tier from what the device says about itself. */
export function initialTier(): Tier {
  if (typeof window === "undefined") return "static";
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return "static";
  const canvas = document.createElement("canvas");
  const gl = canvas.getContext("webgl2") ?? canvas.getContext("webgl");
  if (!gl) return "static";
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? 8;
  const cores = navigator.hardwareConcurrency ?? 4;
  const small = window.matchMedia("(max-width: 767px)").matches;
  const coarse = window.matchMedia("(pointer: coarse)").matches;
  if (small || coarse || memory <= 2 || cores <= 2) return "low";
  // Capable desktops start with every plate; the frame budget steps down if frames run slow.
  if (memory >= 8 && cores >= 8) return "high";
  return "medium";
}

export const PLATE_COUNT: Record<Exclude<Tier, "static">, number> = { high: 120, medium: 84, low: 42 };
