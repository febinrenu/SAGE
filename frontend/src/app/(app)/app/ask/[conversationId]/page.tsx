import type { Metadata } from "next";
import { Suspense } from "react";

import { Skeleton } from "@/components/ui/states";
import { Assistant } from "@/features/ask/assistant";

export const metadata: Metadata = { title: "Conversation" };

async function Conversation({ params }: { params: Promise<{ conversationId: string }> }) {
  const { conversationId } = await params;
  return <Assistant initialConversationId={conversationId} />;
}

export default function ConversationPage({ params }: { params: Promise<{ conversationId: string }> }) {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-[780px] px-4 py-8 md:px-8">
          <Skeleton className="h-6 w-1/2" />
          <Skeleton className="mt-4 h-40 w-full" />
        </div>
      }
    >
      <Conversation params={params} />
    </Suspense>
  );
}
