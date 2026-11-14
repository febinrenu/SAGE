import type { Metadata } from "next";

import { SafetyView } from "@/features/platform/safety";

export const metadata: Metadata = { title: "Safety" };

export default function Page() {
  return <SafetyView />;
}
