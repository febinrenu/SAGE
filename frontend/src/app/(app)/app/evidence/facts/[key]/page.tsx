import type { Metadata } from "next";
import { Suspense } from "react";

import { PageBody } from "@/components/shell/page";
import { Skeleton } from "@/components/ui/states";
import { FactDetailView } from "@/features/evidence/fact-detail";

export const metadata: Metadata = { title: "Fact" };

async function Detail({ params }: { params: Promise<{ key: string }> }) {
  const { key } = await params;
  return <FactDetailView factKey={key} />;
}

export default function FactPage({ params }: { params: Promise<{ key: string }> }) {
  return (
    <Suspense
      fallback={
        <PageBody>
          <Skeleton className="h-10 w-1/2" />
          <Skeleton className="mt-8 h-80 w-full" />
        </PageBody>
      }
    >
      <Detail params={params} />
    </Suspense>
  );
}
