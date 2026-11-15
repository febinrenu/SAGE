/**
 * The scene without WebGL (reduced motion, no GPU, or a device too slow): the same plates as a
 * still composition in CSS. Decorative only; every idea is in the page text.
 */
const PLATES = [
  { top: "14%", left: "58%", w: 300, rot: -14, tone: "bg-white/50", frost: false },
  { top: "24%", left: "68%", w: 240, rot: 8, tone: "bg-aqua/50", frost: false },
  { top: "38%", left: "54%", w: 360, rot: -4, tone: "bg-white/35", frost: true },
  { top: "50%", left: "72%", w: 220, rot: 16, tone: "bg-lime/35", frost: false },
  { top: "62%", left: "60%", w: 280, rot: -10, tone: "bg-white/40", frost: true },
  { top: "72%", left: "76%", w: 200, rot: 4, tone: "bg-aqua/40", frost: false },
];

export function StaticPoster() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      <div className="absolute right-[18%] top-[8%] h-[84%] w-[2px] rotate-[8deg] bg-gradient-to-b from-transparent via-lime-deep/40 to-transparent" />
      {PLATES.map((plate, i) => (
        <span
          key={i}
          className={`absolute h-[18px] rounded-[10px] border border-white/60 shadow-[0_18px_40px_rgb(13_14_14/0.08)] backdrop-blur-sm ${plate.tone} ${plate.frost ? "frosted" : ""}`}
          style={{ top: plate.top, left: plate.left, width: plate.w, transform: `rotate(${plate.rot}deg) skewX(-24deg)` }}
        />
      ))}
    </div>
  );
}
