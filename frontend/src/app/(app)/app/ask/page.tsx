import type { Metadata } from "next";

import { Assistant } from "@/features/ask/assistant";

export const metadata: Metadata = { title: "Ask" };

export default function AskPage() {
  return <Assistant />;
}
