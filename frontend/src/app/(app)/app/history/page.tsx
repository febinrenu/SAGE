import type { Metadata } from "next";

import { HistoryView } from "@/features/platform/history";

export const metadata: Metadata = { title: "History" };

export default function Page() {
  return <HistoryView />;
}
