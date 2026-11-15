"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";

import { Toaster } from "@/components/ui/toast";
import { applyPreferences, usePreferences } from "@/lib/storage/preferences";

function ThemeFollower() {
  const [prefs] = usePreferences();
  useEffect(() => {
    applyPreferences(prefs);
    if (prefs.theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const follow = () => applyPreferences(prefs);
    media.addEventListener("change", follow);
    return () => media.removeEventListener("change", follow);
  }, [prefs]);
  return null;
}

export function Providers({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { staleTime: 60_000, refetchOnWindowFocus: false },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <ThemeFollower />
      {children}
      <Toaster />
    </QueryClientProvider>
  );
}
