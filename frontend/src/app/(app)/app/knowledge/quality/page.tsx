import type { Metadata } from "next";

import { SourceQualityView } from "@/features/knowledge/source-quality";

export const metadata: Metadata = { title: "Source quality" };

export default function SourceQualityPage() {
  return <SourceQualityView />;
}
