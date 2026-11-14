import type { Metadata } from "next";

import { ReliabilityView } from "@/features/evidence/reliability";

export const metadata: Metadata = { title: "Reliability" };

export default function ReliabilityPage() {
  return <ReliabilityView />;
}
