import type { Metadata } from "next";

import { HowItWorksView } from "@/features/platform/how-it-works";

export const metadata: Metadata = { title: "How it decides" };

export default function Page() {
  return <HowItWorksView />;
}
