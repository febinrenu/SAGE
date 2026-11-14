import type { Metadata } from "next";

import { RunsView } from "@/features/evaluation/runs";

export const metadata: Metadata = { title: "Evaluation" };

export default function EvaluationPage() {
  return <RunsView />;
}
