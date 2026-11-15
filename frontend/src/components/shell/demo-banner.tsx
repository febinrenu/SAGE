import { brand } from "@/config/brand";

/**
 * Shown only in the recorded demo (built with NEXT_PUBLIC_SAGE_DEMO=1), so nobody mistakes
 * replayed responses for a live system.
 */
export function DemoBanner() {
  if (process.env.NEXT_PUBLIC_SAGE_DEMO !== "1") return null;
  return (
    <div role="note" className="bg-ink px-4 py-2 text-center text-body-s text-paper text-pretty">
      Recorded demo: every screen shows real output recorded from {brand.name}, but no API runs behind it. Questions are
      answered only if they were recorded; the example questions on the Ask page always work.
    </div>
  );
}
