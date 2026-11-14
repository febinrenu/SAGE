"use client";

import { Check, Copy } from "@phosphor-icons/react";
import { useEffect, useState } from "react";

import { cn } from "@/lib/cn";

export function CopyButton({
  value,
  label = "Copy",
  showLabel = false,
  className,
}: {
  value: string;
  label?: string;
  showLabel?: boolean;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1600);
    return () => clearTimeout(timer);
  }, [copied]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <button
      type="button"
      onClick={copy}
      aria-label={copied ? "Copied" : label}
      title={label}
      className={cn(
        "inline-flex items-center gap-1 rounded-xs px-1 py-0.5 text-body-s text-muted transition-colors hover:text-text",
        className,
      )}
    >
      {copied ? <Check size={14} weight="bold" /> : <Copy size={14} />}
      {showLabel && <span>{copied ? "Copied" : label}</span>}
      <span aria-live="polite" className="sr-only">
        {copied ? "Copied to the clipboard" : ""}
      </span>
    </button>
  );
}
