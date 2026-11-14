"use client";

import * as Popover from "@radix-ui/react-popover";

import { ApiError } from "@/lib/api/errors";
import { useReady } from "@/lib/api/queries";
import { cn } from "@/lib/cn";

/** The live readiness of the API (polled every 30 s while the tab is visible). */
export function Readiness({ compact = false }: { compact?: boolean }) {
  const ready = useReady();
  const error = ready.error instanceof ApiError ? ready.error : null;
  const state = ready.isPending ? "checking" : ready.isSuccess ? "ready" : error?.isOffline ? "offline" : "not-ready";
  const label = {
    checking: "Checking the service",
    ready: "Service ready",
    "not-ready": "Not ready",
    offline: "Service unreachable",
  }[state];
  const reasons = error?.reasons ?? [];

  return (
    <Popover.Root>
      <Popover.Trigger
        className="flex w-full items-center gap-2 rounded-pill px-2 py-1.5 text-body-s text-muted transition-colors hover:bg-surface-sunken hover:text-text"
        aria-label={`${label}. Show details`}
      >
        <span
          aria-hidden
          className={cn(
            "relative inline-flex size-2.5 rounded-pill",
            state === "ready" && "bg-lime-deep",
            state === "checking" && "bg-graphite animate-pulse",
            state === "not-ready" && "bg-amber",
            state === "offline" && "bg-danger",
          )}
        >
          {state === "ready" && <span className="absolute inset-0 animate-ping rounded-pill bg-lime-deep opacity-40" />}
        </span>
        {!compact && <span>{label}</span>}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          side="top"
          align="start"
          sideOffset={8}
          className="z-50 w-72 rounded-m border border-line bg-surface-raised p-4 text-body-s shadow-float"
        >
          <p className="font-medium">{label}</p>
          {ready.isSuccess && (
            <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-muted">
              {Object.entries(ready.data.checks).map(([name, value]) => (
                <div key={name} className="contents">
                  <dt className="capitalize">{name}</dt>
                  <dd className="font-mono">{value}</dd>
                </div>
              ))}
            </dl>
          )}
          {reasons.length > 0 && (
            <ul className="mt-2 list-disc pl-4 text-muted">
              {reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          )}
          {state === "offline" && <p className="mt-2 text-muted">The API did not respond. It may be starting up.</p>}
          <Popover.Arrow className="fill-surface-raised" />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
