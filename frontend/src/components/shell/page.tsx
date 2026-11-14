import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

/** Title block of a workspace page: one heading, one plain-language line, optional actions. */
export function PageHeader({
  title,
  description,
  actions,
  meta,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  meta?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-4 border-b border-line pb-6 md:flex-row md:items-end md:justify-between">
      <div className="min-w-0">
        <h1 className="text-title-l text-balance">{title}</h1>
        {description && <p className="mt-2 max-w-[70ch] text-body text-muted text-pretty">{description}</p>}
        {meta && <div className="mt-3 flex flex-wrap items-center gap-2">{meta}</div>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function PageBody({ children, className, wide = false }: { children: ReactNode; className?: string; wide?: boolean }) {
  return (
    <div className={cn("mx-auto w-full px-4 py-8 md:px-8 md:py-10", wide ? "max-w-[1440px]" : "max-w-[1200px]", className)}>
      {children}
    </div>
  );
}

export function Section({
  title,
  description,
  children,
  className,
  actions,
}: {
  title: ReactNode;
  description?: ReactNode;
  children: ReactNode;
  className?: string;
  actions?: ReactNode;
}) {
  return (
    <section className={cn("mt-10", className)}>
      <div className="mb-4 flex items-end justify-between gap-4">
        <div>
          <h2 className="text-title-m">{title}</h2>
          {description && <p className="mt-1 max-w-[70ch] text-body-s text-muted">{description}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}
