import type { Metadata } from "next";
import { Suspense } from "react";

import { PageBody } from "@/components/shell/page";
import { Skeleton } from "@/components/ui/states";
import { DocumentsView } from "@/features/knowledge/documents";

export const metadata: Metadata = { title: "Knowledge" };

export default function KnowledgePage() {
  return (
    <Suspense
      fallback={
        <PageBody wide>
          <Skeleton className="h-10 w-1/3" />
          <Skeleton className="mt-8 h-96 w-full" />
        </PageBody>
      }
    >
      <DocumentsView />
    </Suspense>
  );
}
