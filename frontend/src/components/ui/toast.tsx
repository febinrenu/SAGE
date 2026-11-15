"use client";

import { CheckCircle, WarningCircle } from "@phosphor-icons/react";
import { useEffect, useSyncExternalStore } from "react";

import { cn } from "@/lib/cn";

/**
 * Short confirmations for things the reader just did (copied, cleared). Never used for errors
 * that need action: those stay on the page. Announced politely to screen readers.
 */
interface ToastItem {
  id: number;
  message: string;
  tone: "success" | "info";
}

let items: ToastItem[] = [];
let sequence = 0;
const listeners = new Set<() => void>();
const EMPTY: ToastItem[] = [];

function emit() {
  listeners.forEach((listener) => listener());
}

export function toast(message: string, tone: ToastItem["tone"] = "success"): void {
  sequence += 1;
  items = [...items.slice(-2), { id: sequence, message, tone }];
  emit();
}

function dismiss(id: number) {
  items = items.filter((item) => item.id !== id);
  emit();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function Toast({ item }: { item: ToastItem }) {
  useEffect(() => {
    const timer = setTimeout(() => dismiss(item.id), 2600);
    return () => clearTimeout(timer);
  }, [item.id]);
  const Icon = item.tone === "success" ? CheckCircle : WarningCircle;
  return (
    <li
      className={cn(
        "pointer-events-auto flex items-center gap-2 rounded-pill bg-ink py-2.5 pl-3.5 pr-4 text-body-s text-paper shadow-float",
        "animate-[rise-in_200ms_cubic-bezier(0.16,1,0.3,1)]",
      )}
    >
      <Icon size={16} weight="fill" className={item.tone === "success" ? "text-lime" : "text-paper"} />
      {item.message}
    </li>
  );
}

export function Toaster() {
  const list = useSyncExternalStore(subscribe, () => items, () => EMPTY);
  return (
    <ol
      aria-live="polite"
      aria-label="Notifications"
      className="pointer-events-none fixed inset-x-0 bottom-5 z-[60] flex flex-col items-center gap-2 px-4"
    >
      {list.map((item) => (
        <Toast key={item.id} item={item} />
      ))}
    </ol>
  );
}
