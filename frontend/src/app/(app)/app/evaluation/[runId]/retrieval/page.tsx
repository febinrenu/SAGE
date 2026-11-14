import type { Metadata } from "next";
import { Suspense } from "react";

import { PageBody } from "@/components/shell/page";
import { Skeleton } from "@/components/ui/states";
import { RetrievalView } from "@/features/evaluation/retrieval";

export const metadata: Metadata = { title: "Retrieval" };

type Params = Promise<{ runId: string }>;

async function View({ params }: { params: Params }) {
  const { runId } = await params;
  return <RetrievalView runId={runId} />;
}

export default function Page({ params }: { params: Params }) {
  return (
    <Suspense
      fallback={
        <PageBody>
          <Skeleton className="h-72 w-full" />
        </PageBody>
      }
    >
      <View params={params} />
    </Suspense>
  );
}
