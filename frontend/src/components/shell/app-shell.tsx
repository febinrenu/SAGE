"use client";

import {
  List,
  MagnifyingGlass,
  PlusCircle,
  SidebarSimple,
  X,
} from "@phosphor-icons/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Suspense,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { Kbd } from "@/components/ui/badges";
import { buttonClass } from "@/components/ui/button";
import { TooltipProvider } from "@/components/ui/overlay";
import { cn } from "@/lib/cn";
import { readLocal, writeLocal } from "@/lib/storage/local";

import { CommandPalette } from "./command-palette";
import { Shortcuts } from "./shortcuts";
import { activeHref, NAV, type NavItem } from "./nav";
import { Readiness } from "./readiness";
import { Wordmark, StrataMark } from "./wordmark";

function NavLink({
  item,
  active,
  collapsed,
  onNavigate,
}: {
  item: NavItem;
  active: boolean;
  collapsed: boolean;
  onNavigate?: () => void;
}) {
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      title={collapsed ? item.label : undefined}
      className={cn(
        "group flex items-center gap-3 rounded-pill px-3 py-2 text-body transition-colors duration-150",
        active
          ? "bg-ink text-paper"
          : "text-muted hover:bg-surface-sunken hover:text-text",
        collapsed && "justify-center px-0",
      )}
    >
      <item.icon
        size={18}
        weight={active ? "fill" : "regular"}
        className="shrink-0"
      />
      {!collapsed && <span className="truncate">{item.label}</span>}
    </Link>
  );
}

function Navigation({
  collapsed,
  onNavigate,
}: {
  collapsed: boolean;
  onNavigate?: () => void;
}) {
  const pathname = usePathname();
  const current = activeHref(pathname);
  return (
    <nav aria-label="Workspace" className="flex flex-col gap-0.5">
      {NAV.map((item) =>
        item.children ? (
          <div
            key={item.href}
            className="mt-3 flex flex-col gap-0.5 first:mt-0"
          >
            {!collapsed && (
              <p className="px-3 pb-1 text-mono-s text-muted">{item.label}</p>
            )}
            {item.children.map((child) => (
              <NavLink
                key={child.href}
                item={child}
                active={current === child.href}
                collapsed={collapsed}
                onNavigate={onNavigate}
              />
            ))}
          </div>
        ) : (
          <NavLink
            key={item.href}
            item={item}
            active={current === item.href}
            collapsed={collapsed}
            onNavigate={onNavigate}
          />
        ),
      )}
    </nav>
  );
}

function readSidebar(): boolean {
  return readLocal("sidebar-collapsed", false);
}

function subscribeSidebar(onChange: () => void): () => void {
  const handler = (event: Event) => {
    if ((event as CustomEvent<string>).detail === "sidebar-collapsed")
      onChange();
  };
  window.addEventListener("sage-storage", handler);
  return () => window.removeEventListener("sage-storage", handler);
}

const GROUPING_SEGMENTS = new Set(["facts", "questions"]);

function crumbs(pathname: string): { label: string; href: string }[] {
  const parts = pathname.split("/").filter(Boolean).slice(1);
  const trail: { label: string; href: string }[] = [
    { label: "Workspace", href: "/app" },
  ];
  let href = "/app";
  for (const part of parts) {
    href += `/${part}`;
    // Path segments that only group detail pages have no page of their own: no crumb.
    if (GROUPING_SEGMENTS.has(part)) continue;
    const nav = NAV.flatMap((n) => [n, ...(n.children ?? [])]).find(
      (n) => n.href === href,
    );
    trail.push({ label: nav?.label ?? decodeURIComponent(part), href });
  }
  return trail;
}

function Breadcrumbs() {
  const trail = crumbs(usePathname());
  return (
    <ol className="flex min-w-0 items-center gap-1.5 text-body-s text-muted">
      {trail.map((crumb, index) => (
        <li key={crumb.href} className="flex min-w-0 items-center gap-1.5">
          {index > 0 && <span aria-hidden>/</span>}
          {index === trail.length - 1 ? (
            <span aria-current="page" className="truncate text-text">
              {crumb.label}
            </span>
          ) : (
            <Link href={crumb.href} className="truncate hover:text-text">
              {crumb.label}
            </Link>
          )}
        </li>
      ))}
    </ol>
  );
}

function NavFallback() {
  return (
    <div className="flex flex-col gap-2 px-3" aria-hidden>
      {Array.from({ length: 8 }, (_, i) => (
        <span key={i} className="h-8 rounded-pill bg-surface-sunken/60" />
      ))}
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const collapsed = useSyncExternalStore(
    subscribeSidebar,
    readSidebar,
    () => false,
  );
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);

  function toggle() {
    writeLocal("sidebar-collapsed", !collapsed);
  }

  return (
    <TooltipProvider>
      <a
        href="#main"
        className="sr-only z-50 rounded-pill bg-ink px-4 py-2 text-paper focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <div className="flex min-h-dvh">
        {/* Desktop sidebar */}
        <aside
          className={cn(
            "sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-line bg-surface-raised/60 px-3 py-4 transition-[width] duration-200 ease-standard lg:flex",
            collapsed ? "w-[68px]" : "w-[248px]",
          )}
        >
          <div
            className={cn(
              "mb-6 flex items-center",
              collapsed ? "justify-center" : "justify-between px-2",
            )}
          >
            <Link
              href="/"
              aria-label="Back to the overview of the product"
              className="text-text"
            >
              {collapsed ? <StrataMark size={22} /> : <Wordmark />}
            </Link>
            {!collapsed && (
              <button
                type="button"
                onClick={toggle}
                aria-label="Collapse the sidebar"
                className="rounded-pill p-1.5 text-muted transition-colors hover:bg-surface-sunken hover:text-text"
              >
                <SidebarSimple size={18} />
              </button>
            )}
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">
            <Suspense fallback={<NavFallback />}>
              <Navigation collapsed={collapsed} />
            </Suspense>
          </div>
          <div className="mt-4 flex flex-col gap-1 border-t border-line pt-3">
            <Readiness compact={collapsed} />
            {collapsed && (
              <button
                type="button"
                onClick={toggle}
                aria-label="Expand the sidebar"
                className="mx-auto rounded-pill p-1.5 text-muted transition-colors hover:bg-surface-sunken hover:text-text"
              >
                <SidebarSimple size={18} />
              </button>
            )}
          </div>
        </aside>

        {/* Mobile navigation sheet */}
        {mobileOpen && (
          <div
            className="fixed inset-0 z-40 lg:hidden"
            role="dialog"
            aria-modal="true"
            aria-label="Workspace navigation"
          >
            <div
              className="absolute inset-0 bg-[rgb(13_14_14/0.35)]"
              onClick={() => setMobileOpen(false)}
            />
            <div className="absolute inset-y-0 left-0 flex w-[min(320px,86vw)] flex-col bg-surface-raised px-3 py-4 shadow-float">
              <div className="mb-6 flex items-center justify-between px-2">
                <Wordmark />
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  aria-label="Close navigation"
                  className="rounded-pill p-2 text-muted hover:bg-surface-sunken"
                >
                  <X size={18} />
                </button>
              </div>
              <div className="min-h-0 flex-1 overflow-y-auto">
                <Suspense fallback={<NavFallback />}>
                  <Navigation
                    collapsed={false}
                    onNavigate={() => setMobileOpen(false)}
                  />
                </Suspense>
              </div>
              <div className="mt-4 border-t border-line pt-3">
                <Readiness />
              </div>
            </div>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-line bg-surface/85 px-4 backdrop-blur-md md:px-6">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              className="rounded-pill p-2 text-muted hover:bg-surface-sunken lg:hidden"
            >
              <List size={20} />
            </button>
            <nav aria-label="Breadcrumb" className="min-w-0 flex-1">
              <Suspense
                fallback={
                  <span className="text-body-s text-muted">Workspace</span>
                }
              >
                <Breadcrumbs />
              </Suspense>
            </nav>
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              className="hidden h-9 items-center gap-2 rounded-pill border border-line-strong px-3 text-body-s text-muted transition-colors hover:text-text md:inline-flex"
            >
              <MagnifyingGlass size={15} /> Search
              <span className="ml-3 flex gap-0.5">
                <Kbd>Ctrl</Kbd>
                <Kbd>K</Kbd>
              </span>
            </button>
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label="Search"
              className="rounded-pill p-2 text-muted hover:bg-surface-sunken md:hidden"
            >
              <MagnifyingGlass size={18} />
            </button>
            <Link href="/app/ask" className={buttonClass("primary", "s")}>
              <PlusCircle size={16} weight="bold" /> New question
            </Link>
          </header>
          <main id="main" tabIndex={-1} className="min-w-0 flex-1 outline-none">
            {children}
          </main>
        </div>
      </div>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
      <Shortcuts />
    </TooltipProvider>
  );
}
