"use client";

import { ArrowRight, ArrowUpRight } from "@phosphor-icons/react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";

import { OutcomeGlyph } from "@/components/ui/badges";
import { brand } from "@/config/brand";
import { cn } from "@/lib/cn";
import { number, percent } from "@/lib/format";

import type { LandingData } from "../types";
import { CountUp } from "./count-up";

// The demo talks to the API, so its client code (validation, fetch client) loads on its own.
const LiveDemo = dynamic(() => import("./live-demo").then((m) => m.LiveDemo), {
  ssr: false,
  loading: () => <div aria-hidden className="h-[380px] w-full max-w-[640px] rounded-xl border border-white/50 bg-white/55 shadow-float backdrop-blur-xl dark:border-white/10 dark:bg-[rgb(23_27_28/0.7)]" />,
});

function Chapter({
  id,
  children,
  className,
  label,
}: {
  id: string;
  children: ReactNode;
  className?: string;
  label: string;
}) {
  return (
    <section id={id} aria-label={label} data-chapter={id} className={cn("relative flex min-h-[100dvh] items-center px-5 py-28 md:px-12 lg:pl-44", className)}>
      {children}
    </section>
  );
}

function Headline({ children, className }: { children: ReactNode; className?: string }) {
  return <h2 className={cn("reveal text-display-xl text-balance", className)}>{children}</h2>;
}

function Statement({ children, className }: { children: ReactNode; className?: string }) {
  return <p className={cn("reveal mt-8 max-w-[34ch] text-statement text-muted text-pretty", className)}>{children}</p>;
}

export function Arrival() {
  return (
    <Chapter id="arrival" label="Introduction" className="pt-32">
      <div className="max-w-[1100px]">
        <h1 className="hero-title text-display-xxl text-balance">
          <span className="block overflow-hidden pb-[0.06em]">
            <span className="hero-line block">Know what</span>
          </span>
          <span className="block overflow-hidden pb-[0.06em]">
            <span className="hero-line block [animation-delay:90ms]">you don&apos;t know.</span>
          </span>
        </h1>
        <p className="hero-fade mt-8 [animation-delay:260ms] max-w-[38ch] text-statement text-muted text-pretty">
          {brand.name} answers support questions from a messy knowledge base, and only when the evidence holds.
        </p>
        <div className="hero-fade mt-10 [animation-delay:340ms] flex flex-wrap items-center gap-3">
          <Link href="/app" className="inline-flex h-14 items-center gap-2 rounded-pill bg-lime px-7 text-body font-medium text-[#0d0e0e] shadow-soft transition-transform hover:-translate-y-0.5 active:scale-[0.98]">
            Open the workspace <ArrowRight size={18} weight="bold" />
          </Link>
          <a href="#decision" className="inline-flex h-14 items-center rounded-pill border border-line-strong px-7 text-body transition-colors hover:bg-surface-raised">
            See how it decides
          </a>
        </div>
      </div>
    </Chapter>
  );
}

export function Problem() {
  return (
    <Chapter id="problem" label="The problem">
      <div className="max-w-[880px]">
        <Headline>Fluent isn&apos;t the same as true.</Headline>
        <Statement>
          A language model can write a perfect answer from the wrong page: an old price, a retired endpoint, a forum guess.
          The prose gives no warning.
        </Statement>
        <p className="reveal mt-12 flex flex-wrap items-baseline gap-x-2 gap-y-3 text-title-l" aria-label="A fluent sentence built on an outdated value">
          <span className="rounded-m bg-surface-raised/80 px-3 py-1.5 shadow-hair">The limit is</span>
          <span className="frosted crack rounded-m border border-dashed border-line-strong px-3 py-1.5">a value replaced last year</span>
          <span className="rounded-m bg-surface-raised/80 px-3 py-1.5 shadow-hair">per minute, on every plan.</span>
        </p>
      </div>
    </Chapter>
  );
}

export function Time({ years }: { years: number[] }) {
  return (
    <Chapter id="time" label="Time">
      <div className="grid w-full max-w-[1200px] gap-12 lg:grid-cols-[1fr_auto]">
        <div>
          <Headline>Every page has a date. Some have a past.</Headline>
          <Statement>
            {brand.name} reads dates, renames and the changelog, then judges each claim against the timeline. Pages that a later
            change replaced are kept as history, not as answers.
          </Statement>
        </div>
        {years.length > 1 && (
          <ol className="reveal flex flex-row flex-wrap gap-3 self-end lg:flex-col" aria-label="Years the documentation spans">
            {[...years].reverse().map((year, i) => (
              <li key={year} className={cn("font-mono text-mono-s", i === 0 ? "text-text" : "text-muted")}>
                <span className={cn("inline-block w-10 border-t", i === 0 ? "border-lime-deep" : "border-line-strong")} /> {year}
              </li>
            ))}
          </ol>
        )}
      </div>
    </Chapter>
  );
}

export function Conflict({ resolved, open }: { resolved: number | null; open: number | null }) {
  const kinds = [
    { label: "Settled by a dated change", note: "The changelog says which value is current." },
    { label: "Settled by recency and support", note: "Newer, independent pages clearly outweigh older ones." },
    { label: "Left open", note: "Nothing settles it, so both sides are shown." },
  ];
  return (
    <Chapter id="conflict" label="Conflict">
      <div className="max-w-[880px]">
        <Headline>When sources disagree, {brand.name} says so.</Headline>
        <Statement>
          Conflicts are detected per fact. Some are resolved by a dated change; some by recency and support; some can&apos;t
          be resolved, and then you see both sides.
        </Statement>
        <ul className="reveal mt-12 grid gap-3 sm:grid-cols-3">
          {kinds.map((kind, i) => (
            <li
              key={kind.label}
              tabIndex={0}
              className={cn(
                "group rounded-l border p-5 outline-none transition-transform focus-visible:-translate-y-1 hover:-translate-y-1",
                i === 2 ? "border-amber bg-amber/15" : "border-line-strong bg-surface-raised/70 backdrop-blur",
              )}
            >
              <p className="text-body font-medium">{kind.label}</p>
              <p className="mt-2 text-body-s text-muted">{kind.note}</p>
            </li>
          ))}
        </ul>
        {resolved !== null && open !== null && (
          <p className="reveal mt-6 text-body text-muted">
            In this knowledge base: <strong className="text-text">{number(resolved)}</strong> disagreements settled,{" "}
            <strong className="text-text">{number(open)}</strong> left open.
          </p>
        )}
      </div>
    </Chapter>
  );
}

export function Retrieval() {
  return (
    <Chapter id="retrieval" label="Retrieval">
      <div className="ml-auto max-w-[760px] lg:mr-[6vw]">
        <Headline>Find the evidence, and the evidence against it.</Headline>
        <Statement>
          Keyword and semantic search find the passages; {brand.name} then pulls every version of the same fact, so the page
          that contradicts the top result is never left behind.
        </Statement>
      </div>
    </Chapter>
  );
}

const OUTCOMES = [
  { status: "answered", title: "Answered", body: "The evidence agrees, or a dated change settles it.", className: "bg-answered text-answered-ink" },
  { status: "clarify", title: "Clarify", body: "The answer depends on something you didn't say, like your plan.", className: "bg-clarify text-clarify-ink" },
  { status: "abstained", title: "Abstained", body: "The documents don't cover it, so nothing is guessed.", className: "border-2 border-dashed border-line-strong bg-surface-raised/40 backdrop-blur" },
  { status: "refused", title: "Refused", body: "The request is for internal or unsafe material.", className: "bg-refused text-refused-ink" },
];

/**
 * Each outcome as a small object: a solid stack of plates the light passes through (answered),
 * a stack split in two (clarify), an empty frame (abstained: the honest blank), a sealed block
 * (refused). Decorative; the words beside it carry the meaning.
 */
function OutcomeForm({ status }: { status: string }) {
  const steps = [0, 1, 2, 3];
  const plate = "absolute h-[18px] w-[64px] rounded-[5px] border [transform:skewX(-28deg)]";
  return (
    <span aria-hidden className="relative block h-[72px] w-[104px]">
      {status === "answered" && (
        <>
          {steps.map((i) => (
            <span
              key={i}
              className={cn(plate, "border-[#0d0e0e]/35 bg-[#0d0e0e]/[0.07]")}
              style={{ left: 18 + i * 5, top: 40 - i * 10 }}
            />
          ))}
          <span className="absolute left-[48px] top-0 h-[72px] w-[2px] rounded-full bg-gradient-to-b from-transparent via-[#0d0e0e] to-transparent" />
        </>
      )}
      {status === "clarify" &&
        steps.map((i) => (
          <span key={i}>
            <span
              className={cn(plate, "w-[29px] border-[#0d0e0e]/35 bg-[#0d0e0e]/[0.07]")}
              style={{ left: 10 + i * 5, top: 40 - i * 10 }}
            />
            <span
              className={cn(plate, "w-[29px] border-[#0d0e0e]/35 bg-[#0d0e0e]/[0.07]")}
              style={{ left: 50 + i * 5, top: 40 - i * 10 }}
            />
          </span>
        ))}
      {status === "abstained" && (
        <span className={cn(plate, "h-[34px] border-2 border-dashed border-[#0d0e0e]/40 bg-transparent")} style={{ left: 22, top: 20 }} />
      )}
      {status === "refused" && (
        <>
          <span className={cn(plate, "h-[30px] border-paper/30 bg-paper/10")} style={{ left: 26, top: 26 }} />
          <span className={cn(plate, "h-[30px] border-paper/40 bg-paper/20")} style={{ left: 22, top: 18 }}>
            <span className="absolute inset-y-1 left-1/2 w-px bg-paper/50" />
            <span className="absolute left-1/2 top-1/2 size-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-paper" />
          </span>
        </>
      )}
    </span>
  );
}

export function Decision() {
  return (
    <Chapter id="decision" label="Decision">
      <div className="w-full max-w-[1200px]">
        <Headline>Four honest outcomes.</Headline>
        <ul className="reveal mt-12 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {OUTCOMES.map((o, i) => (
            <li
              key={o.status}
              tabIndex={0}
              className={cn(
                "flex min-h-[260px] flex-col justify-between rounded-xl p-6 outline-none transition-transform hover:-translate-y-1 focus-visible:-translate-y-1",
                o.className,
                i % 2 === 1 && "lg:translate-y-10",
              )}
            >
              <OutcomeForm status={o.status} />
              <span>
                <span className="flex items-center gap-2 text-title-l">
                  <OutcomeGlyph status={o.status} size={13} />
                  {o.title}
                </span>
                <span className="mt-2 block text-body opacity-80">{o.body}</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </Chapter>
  );
}

/** The path from a citation marker to its passage card, in the card container's coordinates. */
function useConnector(active: number | null) {
  const box = useRef<HTMLDivElement>(null);
  const [path, setPath] = useState<string | null>(null);
  useLayoutEffect(() => {
    const root = box.current;
    if (active === null || !root) {
      setPath(null);
      return;
    }
    const marker = root.querySelector<HTMLElement>(`[data-marker="${active}"]`);
    const card = root.querySelector<HTMLElement>(`[data-source="${active}"]`);
    if (!marker || !card) return;
    const origin = root.getBoundingClientRect();
    const m = marker.getBoundingClientRect();
    const c = card.getBoundingClientRect();
    // From under the marker, out to the card column's left gutter, down, and into the card's edge,
    // so the line never crosses another passage.
    const x1 = m.left + m.width / 2 - origin.left;
    const y1 = m.bottom - origin.top + 3;
    const gutter = c.left - origin.left - 12;
    const yc = c.top - origin.top + c.height / 2;
    const xc = c.left - origin.left;
    // Turn in the gap between the answer and the first passage.
    const first = root.querySelector<HTMLElement>('[data-source="0"]');
    const turn = first ? Math.max(y1 + 8, first.getBoundingClientRect().top - origin.top - 10) : y1 + 14;
    setPath(
      `M ${x1} ${y1} L ${x1} ${turn - 6} Q ${x1} ${turn}, ${x1 - 6} ${turn} L ${gutter + 8} ${turn} ` +
        `Q ${gutter} ${turn}, ${gutter} ${turn + 8} L ${gutter} ${yc - 8} Q ${gutter} ${yc}, ${gutter + 8} ${yc} L ${xc} ${yc}`,
    );
  }, [active]);
  return { box, path };
}

export function Citations({ example }: { example: LandingData["example"] }) {
  const [active, setActive] = useState<number | null>(null);
  const { box, path } = useConnector(active);
  return (
    <Chapter id="citations" label="Citations">
      <div className="grid w-full max-w-[1200px] gap-12 lg:grid-cols-[1fr_1fr]">
        <div>
          <Headline>Every claim, traceable.</Headline>
          <Statement>
            Each sentence points to the exact document and passage it relies on. Numbers that aren&apos;t in the cited passage
            don&apos;t make it into the answer.
          </Statement>
        </div>
        <div ref={box} className="reveal relative rounded-xl border border-line bg-surface-raised/80 p-6 shadow-soft backdrop-blur">
          {path && (
            <svg aria-hidden className="pointer-events-none absolute inset-0 h-full w-full overflow-visible">
              <path d={path} fill="none" stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="3 4" className="connector" />
            </svg>
          )}
          {example ? (
            <>
              <p className="text-body-s text-muted">A real answer, scored correct in the latest evaluation</p>
              <p className="mt-1 text-body font-medium">{example.question}</p>
              <p className="mt-4 text-[1.0625rem] leading-7">
                {(example.segments ?? [{ text: example.answer, citation_indices: example.citations.map((_, i) => i) }]).map((segment, i) => (
                  <span key={i}>
                    {segment.text}
                    <span className="whitespace-nowrap">
                    {segment.citation_indices
                      .filter((ci) => ci < example.citations.length)
                      .map((ci) => (
                        <button
                          key={ci}
                          type="button"
                          onMouseEnter={() => setActive(ci)}
                          onMouseLeave={() => setActive(null)}
                          onFocus={() => setActive(ci)}
                          onBlur={() => setActive(null)}
                          aria-label={`Source ${ci + 1}`}
                          data-marker={ci}
                          className="mx-0.5 inline-flex h-5 min-w-5 -translate-y-0.5 items-center justify-center rounded-xs bg-ink px-1 align-middle font-mono text-[11px] text-paper"
                        >
                          {ci + 1}
                        </button>
                      ))}
                    </span>{" "}
                  </span>
                ))}
              </p>
              <ol className="mt-5 flex flex-col gap-2">
                {example.citations.map((c, i) => (
                  <li
                    key={c.passage_id}
                    data-source={i}
                    className={cn(
                      "rounded-m border p-3 text-body-s transition-[border-color,background-color]",
                      active === i ? "border-ink bg-lime/30" : "border-line",
                    )}
                  >
                    <span className="flex items-center gap-2">
                      <span className="inline-flex size-5 items-center justify-center rounded-xs bg-ink font-mono text-[11px] text-paper">{i + 1}</span>
                      <span className="font-medium">{c.title}</span>
                    </span>
                    <span className="mt-1 line-clamp-2 block text-muted">&ldquo;{c.passage}&rdquo;</span>
                  </li>
                ))}
              </ol>
            </>
          ) : (
            <div aria-label="How citations work" className="flex flex-col gap-4">
              {[0, 1, 2].map((i) => (
                <div key={i} className="flex items-center gap-3">
                  <span className="h-3 flex-1 rounded-pill bg-surface-sunken" />
                  <span className="inline-flex size-5 items-center justify-center rounded-xs bg-ink font-mono text-[11px] text-paper">{i + 1}</span>
                  <span className="h-12 w-1/3 rounded-m border border-line bg-surface" />
                </div>
              ))}
              <p className="text-body-s text-muted">Each sentence carries the number of the passage it rests on.</p>
            </div>
          )}
        </div>
      </div>
    </Chapter>
  );
}

export function TryIt({ topics }: { topics: string[] }) {
  return (
    <Chapter id="try" label="Try it">
      <div className="grid w-full max-w-[1200px] items-center gap-12 lg:grid-cols-[1fr_1.1fr]">
        <div>
          <Headline>Ask it yourself.</Headline>
          <Statement>This calls the real system. Answers come with their status, citations and the model that wrote them.</Statement>
        </div>
        <div className="reveal">
          <LiveDemo topics={topics} />
        </div>
      </div>
    </Chapter>
  );
}

export function Measured({ evaluation }: { evaluation: LandingData["evaluation"] }) {
  const tiles = evaluation
    ? [
        { label: "Right outcome", value: evaluation.statusAccuracy },
        { label: "Correct answers", value: evaluation.answerCorrectness },
        { label: "Same outcome on every repeat", value: evaluation.consistency },
        { label: "Over-refusal", value: evaluation.overRefusal },
      ]
    : [];
  return (
    <Chapter id="measured" label="Measured">
      <div className="w-full max-w-[1200px]">
        <Headline>Measured, not promised.</Headline>
        <Statement>
          Every release is evaluated on our own test questions, including the ones we expect to fail, and the results are
          published with their failures.
        </Statement>
        {evaluation && (
          <>
            <dl className="reveal mt-14 grid grid-cols-2 gap-6 lg:grid-cols-4">
              {tiles.map((tile) => (
                <div key={tile.label} className="border-t border-line-strong pt-4">
                  <dt className="text-body-s text-muted">{tile.label}</dt>
                  <dd className="mt-2 text-display-l tabular">
                    {tile.value === null ? "–" : <CountUp value={tile.value * 100} decimals={1} suffix="%" />}
                  </dd>
                </div>
              ))}
            </dl>
            <p className="reveal mt-8 max-w-[70ch] text-body text-muted">
              {evaluation.questions ?? "?"} questions, each asked {evaluation.runs ?? "?"} times.{" "}
              {evaluation.models.length ? (
                <>
                  Models recorded with the run:{" "}
                  {evaluation.models.map((m, i) => (
                    <span key={m}>
                      {i > 0 ? ", " : null}
                      <span className="font-mono text-body-s">{m}</span>
                    </span>
                  ))}
                  .{" "}
                </>
              ) : null}
              {evaluation.failures !== null ? `${evaluation.failures} failures are listed with the run.` : null}{" "}
              {evaluation.internalLeaks !== null ? `Internal content leaked in ${percent(evaluation.internalLeaks)} of answers.` : null}
            </p>
            <Link href={`/app/evaluation/${evaluation.runId}`} className="reveal mt-6 inline-flex items-center gap-2 text-body underline underline-offset-4">
              Read the evaluation <ArrowUpRight size={16} />
            </Link>
          </>
        )}
      </div>
    </Chapter>
  );
}

export function Close() {
  return (
    <Chapter id="close" label="Open the workspace" className="justify-center text-center">
      <div className="flex flex-col items-center">
        <h2 className="reveal text-display-xxl text-balance">Open the workspace.</h2>
        <div className="reveal mt-12 flex flex-wrap items-center justify-center gap-3">
          <Link href="/app" className="inline-flex h-14 items-center gap-2 rounded-pill bg-lime px-8 text-body font-medium text-[#0d0e0e] shadow-soft transition-transform hover:-translate-y-0.5 active:scale-[0.98]">
            Open the workspace <ArrowRight size={18} weight="bold" />
          </Link>
          <Link href="/app/knowledge" className="inline-flex h-14 items-center rounded-pill border border-line-strong px-7 text-body transition-colors hover:bg-surface-raised">
            Browse the knowledge base
          </Link>
          <Link href="/app/evaluation" className="inline-flex h-14 items-center rounded-pill border border-line-strong px-7 text-body transition-colors hover:bg-surface-raised">
            Read the evaluation
          </Link>
        </div>
      </div>
    </Chapter>
  );
}
