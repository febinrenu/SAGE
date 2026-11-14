import type { Metadata } from "next";
import { Suspense } from "react";

import { PageBody } from "@/components/shell/page";
import { Skeleton } from "@/components/ui/states";
import { CalibrationView } from "@/features/evaluation/calibration";

export const metadata: Metadata = { title: "Confidence calibration" };

type Params = Promise<{ runId: string }>;

async function View({ params }: { params: Params }) {
  const { runId } = await params;
  return <CalibrationView runId={runId} />;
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
