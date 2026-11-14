/**
 * Colour tokens for code that cannot read CSS variables (charts, WebGL shaders).
 * They mirror src/styles/tokens.css exactly; tests/unit/tokens.test.ts fails if they drift.
 */

export const palette = {
  light: {
    paper: "#ede9e6",
    "paper-raised": "#f6f4f1",
    "paper-sunken": "#e4dfdb",
    mist: "#dceaf0",
    aqua: "#c3e1e8",
    "aqua-deep": "#4f8797",
    lime: "#c6ff7a",
    "lime-deep": "#3f6e00",
    lavender: "#d8c9fa",
    "lavender-deep": "#5b3fb0",
    amber: "#f5b544",
    "amber-deep": "#8a5a00",
    danger: "#c0353c",
    ink: "#0d0e0e",
    charcoal: "#2b2d2e",
    graphite: "#50565a",
  },
  dark: {
    paper: "#0f1213",
    "paper-raised": "#171b1c",
    "paper-sunken": "#0a0c0d",
    mist: "#1b2a30",
    aqua: "#23434b",
    "aqua-deep": "#8cc3d1",
    lime: "#c6ff7a",
    "lime-deep": "#b3f060",
    lavender: "#3b2f63",
    "lavender-deep": "#c9b6ff",
    amber: "#f5b544",
    "amber-deep": "#f5c66d",
    danger: "#ff6b70",
    ink: "#ede9e6",
    charcoal: "#d9d5d1",
    graphite: "#a3a8ab",
  },
} as const;

export type Theme = keyof typeof palette;
export type PaletteName = keyof (typeof palette)["light"];

/** Series colours for charts, in order. Lime is reserved for "current / verified". */
export const chartSeries = ["ink", "aqua-deep", "lavender-deep", "amber-deep", "graphite"] as const;

export const motion = {
  instant: 80,
  fast: 160,
  base: 240,
  slow: 420,
  easeStandard: [0.2, 0, 0, 1],
  easeEmphasised: [0.16, 1, 0.3, 1],
} as const;
