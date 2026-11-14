import type { Metadata } from "next";
import { Suspense } from "react";

import { PageBody } from "@/components/shell/page";
import { Skeleton } from "@/components/ui/states";
import { DocumentDetailView } from "@/features/knowledge/document-detail";

export const metadata: Metadata = { title: "Document" };

async function Detail({ params }: { params: Promise<{ docId: string }> }) {
  const { docId } = await params;
  return <DocumentDetailView docId={decodeURIComponent(docId)} />;
}

export default function DocumentPage({ params }: { params: Promise<{ docId: string }> }) {
  return (
    <Suspense
      fallback={
        <PageBody>
          <Skeleton className="h-10 w-1/2" />
          <Skeleton className="mt-6 h-64 w-full" />
        </PageBody>
      }
    >
      <Detail params={params} />
    </Suspense>
  );
}
