"use client";

import { ArrowDown } from "@phosphor-icons/react";
import Link from "next/link";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { OutcomeGlyph } from "@/components/ui/badges";
import { UnavailableMetric } from "@/components/ui/states";
import { useOverview } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { number } from "@/lib/format";

/** The decision order, exactly as the policy applies it: the first rule that fires decides. */
const RULES = [
  { status: "refused", rule: "The request tries to change the assistant, reveal hidden material or send card data." },
  { status: "refused", rule: "Several words in the question appear only in internal notes." },
  { status: "abstained", rule: "The question asks about the future." },
  { status: "abstained", rule: "The question names something the documentation never mentions." },
  { status: "abstained", rule: "Nothing relevant is retrieved." },
  { status: "answered", rule: "The question asks how to do something: the steps are answered from the evidence." },
  { status: "clarify", rule: "The answer depends on a condition the question leaves open (a yes/no question is answered per condition instead)." },
  { status: "abstained", rule: "The sources disagree and nothing settles which value is current." },
  { status: "answered", rule: "Otherwise the evidence answers, and the answer must pass validation or fall back to quoting the evidence." },
];

export function HowItWorksView() {
  const overview = useOverview();
  const corpus = overview.data?.corpus;
  const evidence = overview.data?.evidence;
  const value = (n: number | undefined) => (n === undefined ? <UnavailableMetric label="–" /> : number(n));

  const stages = [
    {
      name: "Parse",
      what: "Markdown, HTML, forum threads, CSV and PDF become passages, each a citable unit with a stable id. Hidden HTML is kept aside for scanning.",
      count: <>{value(corpus?.passages)} passages from {value(corpus?.documents)} public documents</>,
    },
    {
      name: "Understand",
      what: "Each page gets a date (or stays undated, never guessed), a type from its structure, an audience, a quarantine scan and its near-duplicates.",
      count: <>{value(corpus?.dated)} dated, {value(corpus?.quarantined_spans)} spans quarantined</>,
    },
    {
      name: "Extract",
      what: "A model proposes claims and change events; a claim is kept only if its value appears word for word in its passage. Renames become aliases.",
      count: <>{value(evidence?.claims)} verified claims, {value(evidence?.change_events)} changelog events</>,
    },
    {
      name: "Judge",
      what: "Claims about the same property are grouped and judged against the changelog timeline; reliability is learned from how often each source was right.",
      count: <>{value(evidence?.fact_states)} facts, {value(evidence ? evidence.conflicts.resolved + evidence.conflicts.unresolved : undefined)} disagreements</>,
    },
    {
      name: "Answer",
      what: "The question is guarded, evidence is retrieved (keyword and semantic), a rule-based policy decides the outcome, and only then may a model word the answer.",
      count: <>Every answer carries its status, citations, conflicts and the model used</>,
    },
  ];

  return (
    <PageBody>
      <PageHeader
        title="How it decides"
        description="The pipeline from documents to answers, with live counts from this deployment, and the exact order of rules that decides every outcome."
      />

      <Section title="From documents to evidence">
        <ol className="flex flex-col">
          {stages.map((stage, i) => (
            <li key={stage.name} className="flex flex-col items-stretch">
              <div className="grid gap-3 rounded-l border border-line p-5 md:grid-cols-[140px_1fr_260px] md:items-center">
                <p className="text-title-m">{stage.name}</p>
                <p className="text-body text-muted text-pretty">{stage.what}</p>
                <p className="rounded-m bg-surface-sunken px-3 py-2 text-body-s">{stage.count}</p>
              </div>
              {i < stages.length - 1 && <ArrowDown size={18} className="my-1.5 self-center text-muted" aria-hidden />}
            </li>
          ))}
        </ol>
      </Section>

      <Section title="The decision, rule by rule" description="Applied in this order before any model is called; the first rule that fires decides. This is why asking again gives the same outcome.">
        <ol className="flex flex-col gap-2">
          {RULES.map((rule, i) => (
            <li key={i} className="flex items-start gap-4 rounded-m border border-line px-4 py-3">
              <span className="w-6 shrink-0 pt-0.5 text-right font-mono text-mono-s text-muted">{i + 1}</span>
              <span
                className={cn(
                  "mt-0.5 inline-flex size-6 shrink-0 items-center justify-center rounded-s",
                  rule.status === "answered" && "bg-answered text-answered-ink",
                  rule.status === "clarify" && "bg-clarify text-clarify-ink",
                  rule.status === "abstained" && "bg-abstained text-abstained-ink",
                  rule.status === "refused" && "bg-refused text-refused-ink",
                )}
              >
                <OutcomeGlyph status={rule.status} size={10} />
              </span>
              <span className="text-body">
                <span className="font-medium capitalize">{rule.status}</span>
                <span className="text-muted"> when </span>
                {rule.rule.charAt(0).toLowerCase() + rule.rule.slice(1)}
              </span>
            </li>
          ))}
        </ol>
      </Section>

      <Section title="Where to look next">
        <div className="flex flex-wrap gap-2">
          {[
            ["/app/knowledge/quality", "Source quality"],
            ["/app/evidence/reliability", "Learned reliability"],
            ["/app/evidence/timeline", "The changelog timeline"],
            ["/app/evaluation", "Evaluation results"],
            ["/app/safety", "Safety"],
          ].map(([href, label]) => (
            <Link key={href} href={href} className="rounded-pill border border-line-strong px-4 py-1.5 text-body-s hover:bg-surface-raised">
              {label}
            </Link>
          ))}
        </div>
      </Section>
    </PageBody>
  );
}
