"use client";

import { useSyncExternalStore } from "react";

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

/** The current URL fragment, decoded, without the leading '#'. */
export function useHash(): string {
  const raw = useSyncExternalStore(subscribe, () => window.location.hash, () => "");
  try {
    return decodeURIComponent(raw.slice(1));
  } catch {
    return raw.slice(1);
  }
}
