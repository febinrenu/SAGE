"use client";

import * as Collapsible from "@radix-ui/react-collapsible";
import { CaretDown, GitDiff, Lightning, Robot, Scales, Warning } from "@phosphor-icons/react";
import Link from "next/link";
import { motion } from "motion/react";
import { useState } from "react";

import { Badge, Mono, StatusBadge } from "@/components/ui/badges";
import { CopyButton } from "@/components/ui/copy-button";
import { Tooltip } from "@/components/ui/overlay";
import type { ValidatedAskResponse } from "@/lib/api/ask-schema";
import { cn } from "@/lib/cn";
import { date, describeReason, docType, humanize, ms } from "@/lib/format";
import { useMotionAllowed } from "@/lib/storage/preferences";

import { answerAsMarkdown } from "./markdown";
import type { PassageTarget } from "./passage-drawer";
import { StageWaterfall } from "./stage-waterfall";

type Response = ValidatedAskResponse;
type Citation = Response["citations"][number];
type Conflict = Response["conflicts"][number];

const FALLBACK = "extractive-fallback";
const RULES = "rule-based";

function CitationMarker({ index, citation, onOpen }: { index: number; citation: Citation; onOpen: (t: PassageTarget) => void }) {
  return (
    <Tooltip content={<span>{citation.title}</span>}>
      <button
        type="button"
        onClick={() => onOpen({ docId: citation.doc_id, passageId: citation.passage_id, title: citation.title })}
        aria-label={`Source ${index + 1}: ${citation.title}`}
        className="mx-0.5 inline-flex h-5 min-w-5 -translate-y-0.5 items-center justify-center rounded-xs bg-ink px-1 align-middle font-mono text-[11px] text-paper transition-transform hover:-translate-y-1"
      >
        {index + 1}
      </button>
    </Tooltip>
  );
}

function AnswerText({ response, onOpen }: { response: Response; onOpen: (t: PassageTarget) => void }) {
  if (response.answer_segments?.length) {
    return (
      <p className="text-[1.0625rem] leading-7 text-pretty">
        {response.answer_segments.map((segment, i) => (
          <span key={i}>
            {segment.text}
            <span className="whitespace-nowrap">
            {segment.citation_indices.map((ci) =>
              response.citations[ci] ? (
                <CitationMarker key={ci} index={ci} citation={response.citations[ci]} onOpen={onOpen} />
              ) : null,
            )}
            </span>{" "}
          </span>
        ))}
      </p>
    );
  }
  return <p className="text-[1.0625rem] leading-7 text-pretty whitespace-pre-line">{response.answer}</p>;
}

function CitationList({ citations, onOpen }: { citations: Citation[]; onOpen: (t: PassageTarget) => void }) {
  return (
    <ol className="grid gap-2 md:grid-cols-2">
      {citations.map((citation, i) => (
        <li key={citation.passage_id}>
          <button
            type="button"
            onClick={() => onOpen({ docId: citation.doc_id, passageId: citation.passage_id, title: citation.title })}
            className="group flex h-full w-full flex-col gap-1.5 rounded-m border border-line bg-surface p-3 text-left transition-[border-color,transform] duration-150 hover:-translate-y-0.5 hover:border-line-strong"
          >
            <span className="flex items-center gap-2">
              <span className="inline-flex size-5 shrink-0 items-center justify-center rounded-xs bg-ink font-mono text-[11px] text-paper">
                {i + 1}
              </span>
              <span className="truncate text-body-s font-medium">{citation.title}</span>
            </span>
            <span className="line-clamp-3 text-body-s text-muted">&ldquo;{citation.passage}&rdquo;</span>
            <span className="mt-auto flex items-center gap-2 text-mono-s text-muted">
              <span>{docType(citation.doc_type)}</span>
              <span aria-hidden>/</span>
              <span>{citation.date ? date(citation.date) : "Undated"}</span>
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}

export function ConflictCard({ conflict }: { conflict: Conflict }) {
  const unresolved = conflict.status === "unresolved";
  const [open, setOpen] = useState(unresolved);
  return (
    <Collapsible.Root
      open={open}
      onOpenChange={setOpen}
      className={cn("rounded-m border px-4 py-3", unresolved ? "border-amber bg-amber/15" : "border-line bg-surface")}
    >
      <Collapsible.Trigger className="flex w-full items-center gap-2 text-left text-body-s">
        {unresolved ? <Warning size={16} weight="fill" className="text-amber-deep" /> : <GitDiff size={16} />}
        <span className="flex-1 font-medium">
          {unresolved ? "The sources disagree, and nothing settles it" : "The sources disagree; this was settled"}
        </span>
        <Badge tone={unresolved ? "amber" : "neutral"}>{humanize(conflict.basis)}</Badge>
        <CaretDown size={14} className={cn("transition-transform", open && "rotate-180")} />
      </Collapsible.Trigger>
      <Collapsible.Content className="mt-3 flex flex-col gap-3">
        {conflict.resolution && <p className="text-body-s text-text">{conflict.resolution}</p>}
        <ul className="flex flex-col gap-1.5">
          {conflict.values.map((value) => (
            <li key={value.value} className="flex flex-wrap items-baseline gap-2 text-body-s">
              <span className="rounded-xs bg-surface-sunken px-1.5 py-0.5 font-medium">{value.value}</span>
              <span className="text-muted">in {value.doc_ids.join(", ")}</span>
            </li>
          ))}
        </ul>
        <Link href={`/app/evidence/facts/${conflict.fact_key}`} className="self-start text-body-s underline underline-offset-4">
          See how this fact was judged
        </Link>
      </Collapsible.Content>
    </Collapsible.Root>
  );
}

function ModelBadge({ model }: { model: string }) {
  if (model === FALLBACK) {
    return (
      <Badge tone="aqua" title="No model wrote this: the answer quotes the evidence directly.">
        <Lightning size={12} weight="fill" /> extractive, no model
      </Badge>
    );
  }
  if (model === RULES) {
    return (
      <Badge title="Decided by rules before any model was called.">
        <Scales size={12} /> decided by rules
      </Badge>
    );
  }
  return (
    <Badge tone="ink">
      <Robot size={12} /> {model}
    </Badge>
  );
}

export function ResponseCard({
  question,
  response,
  onOpenPassage,
  onChoose,
  showDetails,
  choosing,
}: {
  question: string;
  response: Response;
  onOpenPassage: (target: PassageTarget) => void;
  onChoose: (option: string) => void;
  showDetails: boolean;
  choosing: boolean;
}) {
  const animate = useMotionAllowed();
  const [details, setDetails] = useState(showDetails);
  const confidence = response.confidence;

  return (
    <motion.article
      initial={animate ? { opacity: 0, y: 10 } : false}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.32, ease: [0.16, 1, 0.3, 1] }}
      className="plate rounded-l p-5 md:p-6"
      aria-label={`Answer: ${response.status}`}
    >
      <header className="mb-4 flex flex-wrap items-center gap-2">
        <StatusBadge status={response.status} />
        <span className="text-body-s text-muted">{describeReason(response.reason_code)}</span>
      </header>

      {response.answer && <AnswerText response={response} onOpen={onOpenPassage} />}

      {response.status === "clarify" && response.clarification && (
        <div className="mt-4 flex flex-col gap-2">
          <p className="text-body-s text-muted">Choose one to continue this conversation:</p>
          <div className="flex flex-wrap gap-2">
            {response.clarification.options.map((option) => (
              <button
                key={option}
                type="button"
                disabled={choosing}
                onClick={() => onChoose(option)}
                className="rounded-pill border border-lavender-deep/40 bg-lavender px-4 py-1.5 text-body-s font-medium text-clarify-ink transition-transform hover:-translate-y-0.5 disabled:opacity-50"
              >
                {option}
              </button>
            ))}
          </div>
        </div>
      )}

      {response.conflicts.length > 0 && (
        <div className="mt-5 flex flex-col gap-2">
          {response.conflicts.map((conflict) => (
            <ConflictCard key={conflict.fact_key} conflict={conflict} />
          ))}
        </div>
      )}

      {response.citations.length > 0 && (
        <div className="mt-5">
          <h3 className="mb-2 text-body-s font-medium text-muted">
            {response.citations.length === 1 ? "Source" : `Sources (${response.citations.length})`}
          </h3>
          <CitationList citations={response.citations} onOpen={onOpenPassage} />
        </div>
      )}

      {response.warnings.length > 0 && (
        <ul className="mt-4 flex flex-col gap-1 text-body-s text-muted">
          {response.warnings.map((warning) => (
            <li key={warning} className="flex gap-2">
              <Warning size={14} className="mt-0.5 shrink-0" /> {warning}
            </li>
          ))}
        </ul>
      )}

      <footer className="mt-5 flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-line pt-3 text-body-s text-muted">
        <ModelBadge model={response.model} />
        <span className="font-mono text-mono-s tabular">{ms(response.latency_ms)}</span>
        {confidence && (
          <Tooltip
            content={
              confidence.calibrated
                ? "Fitted to how often answers like this were correct in evaluation."
                : "Uncalibrated: a guide to how strong the evidence is, not a measured probability."
            }
          >
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-flex h-1.5 w-12 overflow-hidden rounded-pill bg-surface-sunken" aria-hidden>
                <span className="bg-ink" style={{ width: `${Math.round(confidence.score * 100)}%` }} />
              </span>
              {confidence.label} confidence{!confidence.calibrated && " (uncalibrated)"}
            </span>
          </Tooltip>
        )}
        <span className="ml-auto flex items-center gap-1">
          <Mono>{response.request_id.slice(0, 8)}</Mono>
          <CopyButton value={response.request_id} label="Copy request id" confirmation="Request id copied" />
          <CopyButton value={answerAsMarkdown(question, response)} label="Copy answer as Markdown" confirmation="Answer copied with its sources" showLabel />
        </span>
      </footer>

      <Collapsible.Root open={details} onOpenChange={setDetails} className="mt-2">
        <Collapsible.Trigger className="flex items-center gap-1.5 text-body-s text-muted hover:text-text">
          <CaretDown size={13} className={cn("transition-transform", details && "rotate-180")} />
          Why this answer
        </Collapsible.Trigger>
        <Collapsible.Content className="mt-3 grid gap-4 rounded-m bg-surface-sunken p-4 md:grid-cols-2">
          <div className="flex flex-col gap-2 text-body-s">
            <p className="font-medium">Reasoning</p>
            <p className="text-muted">{response.reasoning_summary || "No further detail."}</p>
            <p className="font-medium">Rule that decided</p>
            <Mono>{response.reason_code}</Mono>
            {confidence && Object.keys(confidence.factors).length > 0 && (
              <>
                <p className="font-medium">Confidence factors</p>
                <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-0.5 text-muted">
                  {Object.entries(confidence.factors).map(([name, value]) => (
                    <div key={name} className="contents">
                      <dt>{humanize(name)}</dt>
                      <dd className="font-mono tabular">{Number.isInteger(value) ? value : value.toFixed(2)}</dd>
                    </div>
                  ))}
                </dl>
              </>
            )}
          </div>
          <div className="flex flex-col gap-2 text-body-s">
            <p className="font-medium">Where the time went</p>
            <StageWaterfall timings={response.timings_ms} total={response.latency_ms} />
          </div>
        </Collapsible.Content>
      </Collapsible.Root>
    </motion.article>
  );
}
