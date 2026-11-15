"use client";

import { ArrowClockwise, CloudSlash, Hourglass, WarningOctagon } from "@phosphor-icons/react";
import type { ReactNode } from "react";

import { ApiError } from "@/lib/api/errors";
import { cn } from "@/lib/cn";

import { Button } from "./button";
import { CopyButton } from "./copy-button";

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("animate-pulse rounded-s bg-surface-sunken", className)} />;
}

export function EmptyState({
  title,
  children,
  action,
  className,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-start gap-2 rounded-l border border-dashed border-line-strong p-8", className)}>
      <p className="text-title-m">{title}</p>
      {children && <div className="max-w-[60ch] text-body text-muted">{children}</div>}
      {action}
    </div>
  );
}

/** Any failure, with the backend's code, message and request id (copyable for support). */
export function ErrorState({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  if (error instanceof ApiError && error.isNotReady) {
    return <NotReadyState reasons={error.reasons} onRetry={onRetry} className={className} />;
  }
  const api = error instanceof ApiError ? error : null;
  const offline = api?.isOffline;
  return (
    <div role="alert" className={cn("flex flex-col gap-3 rounded-l border border-line-strong bg-surface-raised p-6", className)}>
      <div className="flex items-center gap-2 text-title-m">
        {offline ? <CloudSlash size={20} weight="duotone" /> : <WarningOctagon size={20} weight="duotone" />}
        {offline ? "The service can't be reached" : api?.isNotFound ? "Not available" : "Something went wrong"}
      </div>
      <p className="max-w-[60ch] text-body text-muted">
        {api?.isNotFound
          ? "It does not exist, or it is not published for customers."
          : api?.message ?? "The request failed."}
      </p>
      {api && !offline && (
        <dl className="flex flex-wrap items-center gap-x-4 gap-y-1 text-body-s text-muted">
          <dt className="sr-only">Error code</dt>
          <dd className="font-mono">{api.code}</dd>
          {api.requestId && (
            <>
              <dt className="sr-only">Request id</dt>
              <dd className="flex items-center gap-1 font-mono">
                {api.requestId}
                <CopyButton value={api.requestId} label="Copy request id" confirmation="Request id copied" />
              </dd>
            </>
          )}
        </dl>
      )}
      {onRetry && (
        <Button size="s" onClick={onRetry} className="self-start">
          <ArrowClockwise size={14} /> Try again
        </Button>
      )}
    </div>
  );
}

/** 503 is information, not a crash: say what is missing. */
export function NotReadyState({
  reasons,
  onRetry,
  className,
}: {
  reasons: string[];
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div role="status" className={cn("flex flex-col gap-3 rounded-l border border-line-strong bg-mist p-6", className)}>
      <div className="flex items-center gap-2 text-title-m">
        <Hourglass size={20} weight="duotone" /> The knowledge base is not ready yet
      </div>
      {reasons.length > 0 ? (
        <ul className="list-disc pl-5 text-body text-muted">
          {reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      ) : (
        <p className="text-body text-muted">The service reported that it is still loading.</p>
      )}
      {onRetry && (
        <Button size="s" onClick={onRetry} className="self-start">
          <ArrowClockwise size={14} /> Check again
        </Button>
      )}
    </div>
  );
}

/** A metric whose source is missing. Never an estimate. */
export function UnavailableMetric({ label = "Not measured" }: { label?: string }) {
  return <span className="text-body-s text-muted italic">{label}</span>;
}

/**
 * A horizontally scrollable region for wide tables: keyboard users can focus it and scroll,
 * and screen readers hear what it holds.
 */
export function ScrollRegion({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className={cn("min-w-0 overflow-x-auto", className)}>
      {children}
    </div>
  );
}
