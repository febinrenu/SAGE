import { brand } from "@/config/brand";
import { cn } from "@/lib/cn";

/**
 * The mark: three offset plates (documents in strata) cut by one bright line (the changelog
 * that settles them). Original geometry; the name is set in the UI typeface.
 */
export function StrataMark({ size = 22, className }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden className={className}>
      <rect x="2" y="3" width="16" height="4.2" rx="1.4" fill="currentColor" opacity="0.32" />
      <rect x="5" y="9.9" width="16" height="4.2" rx="1.4" fill="currentColor" opacity="0.62" />
      <rect x="3.5" y="16.8" width="16" height="4.2" rx="1.4" fill="currentColor" />
      <path d="M12 1.5 V22.5" stroke="var(--lime)" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function Wordmark({ className, size = 22 }: { className?: string; size?: number }) {
  return (
    <span className={cn("inline-flex items-center gap-2 font-medium tracking-[-0.03em]", className)}>
      <StrataMark size={size} />
      <span style={{ fontSize: size * 0.95 }}>{brand.name}</span>
    </span>
  );
}
