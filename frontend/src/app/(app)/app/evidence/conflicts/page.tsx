import type { Metadata } from "next";

import { ConflictsView } from "@/features/evidence/conflicts";

export const metadata: Metadata = { title: "Conflicts" };

export default function ConflictsPage() {
  return <ConflictsView />;
}
