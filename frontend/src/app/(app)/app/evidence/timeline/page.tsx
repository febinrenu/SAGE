import type { Metadata } from "next";

import { TimelineView } from "@/features/evidence/timeline";

export const metadata: Metadata = { title: "Change timeline" };

export default function TimelinePage() {
  return <TimelineView />;
}
