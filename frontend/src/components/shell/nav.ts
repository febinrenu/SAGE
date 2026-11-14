import {
  ChartLineUp,
  ChatCircleText,
  ClockCounterClockwise,
  Cpu,
  FlowArrow,
  Gear,
  GitDiff,
  Graph,
  Lighthouse,
  Books,
  ShieldCheck,
  SquaresFour,
  Strategy,
  TreeStructure,
  type Icon,
} from "@phosphor-icons/react";

export interface NavItem {
  href: string;
  label: string;
  icon: Icon;
  /** Shown in the command palette to help it find the page. */
  keywords?: string;
  children?: NavItem[];
}

export const NAV: NavItem[] = [
  { href: "/app", label: "Overview", icon: SquaresFour, keywords: "dashboard home statistics" },
  { href: "/app/ask", label: "Ask", icon: ChatCircleText, keywords: "question assistant chat answer" },
  {
    href: "/app/knowledge",
    label: "Knowledge",
    icon: Books,
    keywords: "documents pages sources",
    children: [
      { href: "/app/knowledge", label: "Documents", icon: Books, keywords: "documents list" },
      { href: "/app/knowledge/quality", label: "Source quality", icon: Lighthouse, keywords: "dates duplicates corrections quarantine" },
    ],
  },
  {
    href: "/app/evidence",
    label: "Evidence",
    icon: Graph,
    keywords: "facts claims",
    children: [
      { href: "/app/evidence", label: "Facts", icon: Graph, keywords: "fact states" },
      { href: "/app/evidence/conflicts", label: "Conflicts", icon: GitDiff, keywords: "disagreements contradictions" },
      { href: "/app/evidence/timeline", label: "Timeline", icon: ClockCounterClockwise, keywords: "changelog changes renames" },
      { href: "/app/evidence/reliability", label: "Reliability", icon: Strategy, keywords: "trust authority beta" },
    ],
  },
  { href: "/app/evaluation", label: "Evaluation", icon: ChartLineUp, keywords: "runs metrics accuracy harness" },
  { href: "/app/models", label: "Models", icon: Cpu, keywords: "providers profiles keys" },
  { href: "/app/safety", label: "Safety", icon: ShieldCheck, keywords: "injection quarantine refusals leaks" },
  { href: "/app/how-it-works", label: "How it decides", icon: TreeStructure, keywords: "pipeline architecture decisions" },
  { href: "/app/history", label: "History", icon: FlowArrow, keywords: "conversations past questions" },
  { href: "/app/settings", label: "Settings", icon: Gear, keywords: "preferences theme motion" },
];

export function flatNav(items: NavItem[] = NAV): NavItem[] {
  return items.flatMap((item) => (item.children ? item.children : [item]));
}

/** The nav entry a path belongs to (longest matching prefix). */
export function activeHref(pathname: string): string {
  const all = flatNav();
  const match = all
    .filter((item) => pathname === item.href || pathname.startsWith(`${item.href}/`))
    .sort((a, b) => b.href.length - a.href.length)[0];
  return match?.href ?? "/app";
}
