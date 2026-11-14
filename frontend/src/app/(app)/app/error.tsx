"use client";

import { PageBody } from "@/components/shell/page";
import { ErrorState } from "@/components/ui/states";

export default function WorkspaceError({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <PageBody>
      <ErrorState error={error} onRetry={reset} />
    </PageBody>
  );
}
