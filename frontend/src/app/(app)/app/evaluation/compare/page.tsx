import type { Metadata } from "next";
import { Suspense } from "react";

import { PageBody } from "@/components/shell/page";
import { Skeleton } from "@/components/ui/states";
import { CompareView } from "@/features/evaluation/compare";

export const metadata: Metadata = { title: "Compare runs" };

export default function ComparePage() {
  return (
    <Suspense
      fallback={
        <PageBody>
          <Skeleton className="h-72 w-full" />
        </PageBody>
      }
    >
      <CompareView />
    </Suspense>
  );
}
