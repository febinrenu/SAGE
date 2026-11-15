import Link from "next/link";

import { Wordmark } from "@/components/shell/wordmark";

export default function NotFound() {
  return (
    <main className="relative grid min-h-[100dvh] place-items-center overflow-hidden bg-surface px-5">
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(90%_70%_at_75%_15%,var(--mist)_0%,transparent_60%)]" />
      <div aria-hidden className="pointer-events-none absolute right-[8%] top-1/2 hidden h-64 w-48 -translate-y-1/2 rotate-[8deg] rounded-xl border border-dashed border-line-strong frosted md:block" />
      <div className="relative w-full max-w-[720px]">
        <Wordmark size={24} />
        <p className="mt-16 font-mono text-mono-s text-muted">404</p>
        <h1 className="mt-3 text-display-xl text-balance">No evidence for this page.</h1>
        <p className="mt-6 max-w-[48ch] text-statement text-muted text-pretty">
          The address does not match anything that is published. Rather than guess, here is where to go instead.
        </p>
        <div className="mt-10 flex flex-wrap gap-3">
          <Link href="/" className="inline-flex h-12 items-center rounded-pill bg-ink px-6 text-body font-medium text-paper">
            Back to the start
          </Link>
          <Link href="/app" className="inline-flex h-12 items-center rounded-pill border border-line-strong px-6 text-body hover:bg-surface-raised">
            Open the workspace
          </Link>
        </div>
      </div>
    </main>
  );
}
