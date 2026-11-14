import type { Metadata } from "next";
import { Suspense } from "react";

import { PageBody } from "@/components/shell/page";
import { Skeleton } from "@/components/ui/states";
import { QuestionDetailView } from "@/features/evaluation/question-detail";

export const metadata: Metadata = { title: "Question" };

type Params = Promise<{ runId: string; itemId: string }>;

async function View({ params }: { params: Params }) {
  const { runId, itemId } = await params;
  return (
    <QuestionDetailView runId={runId} itemId={decodeURIComponent(itemId)} />
  );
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
