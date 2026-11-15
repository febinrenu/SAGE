import { ImageResponse } from "next/og";

import { brand } from "@/config/brand";

export const alt = `${brand.name}: ${brand.tagline}`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

/** Stacked plates, one cracked and one lit: the landing page's motif, drawn flat. */
const PLATES = [
  { top: 120, left: 740, color: "rgba(255,255,255,0.75)", border: "rgba(13,14,14,0.12)" },
  { top: 175, left: 770, color: "rgba(214,238,240,0.85)", border: "rgba(13,14,14,0.12)" },
  { top: 230, left: 735, color: "rgba(255,255,255,0.55)", border: "rgba(13,14,14,0.3)", dashed: true },
  { top: 285, left: 760, color: "rgba(198,255,122,0.95)", border: "rgba(13,14,14,0.15)" },
  { top: 340, left: 745, color: "rgba(255,255,255,0.75)", border: "rgba(13,14,14,0.12)" },
];

export default function OpengraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          position: "relative",
          background: "linear-gradient(135deg, #ede9e6 0%, #e3ecee 100%)",
          color: "#0d0e0e",
          padding: 80,
        }}
      >
        {PLATES.map((plate, index) => (
          <div
            key={index}
            style={{
              position: "absolute",
              top: plate.top,
              left: plate.left,
              width: 340,
              height: 150,
              borderRadius: 22,
              background: plate.color,
              border: `2px ${plate.dashed ? "dashed" : "solid"} ${plate.border}`,
              transform: "skewY(-8deg)",
              boxShadow: "0 20px 40px rgba(60,70,72,0.12)",
            }}
          />
        ))}
        <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", height: "100%", width: 620 }}>
          <div style={{ fontSize: 40, fontWeight: 600, letterSpacing: -1 }}>{brand.name}</div>
          <div style={{ display: "flex", flexDirection: "column" }}>
            <div style={{ fontSize: 84, lineHeight: 1.02, letterSpacing: -3, fontWeight: 500 }}>{brand.tagline}</div>
            <div style={{ fontSize: 26, lineHeight: 1.4, marginTop: 28, color: "#4a5154" }}>
              Answers with citations, flags disagreements, declines when the evidence does not hold.
            </div>
          </div>
        </div>
      </div>
    ),
    size,
  );
}
