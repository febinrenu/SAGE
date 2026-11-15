"use client";

import { ArrowUpRight, ArrowUp } from "@phosphor-icons/react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { OutcomeGlyph, StatusBadge } from "@/components/ui/badges";
import type { ValidatedAskResponse } from "@/lib/api/ask-schema";
import { ApiError } from "@/lib/api/errors";
import { ask } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { describeReason, ms } from "@/lib/format";

import { stage } from "../stage/store";

/** The real system, asked through the same proxy the workspace uses. */
export function LiveDemo({ topics }: { topics: string[] }) {
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<ValidatedAskResponse | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  async function send(text: string) {
    const value = text.trim();
    if (!value || pending) return;
    setPending(true);
    setError(null);
    stage.demoTarget = 1;
    try {
      setResult(await ask({ question: value }));
    } catch (failure) {
      setResult(null);
      setError(failure instanceof ApiError ? failure : new ApiError(0, "offline", "The service could not be reached.", null));
    } finally {
      setPending(false);
      stage.demoTarget = 0;
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void send(question);
  }

  return (
    <div className="relative w-full max-w-[640px] overflow-hidden rounded-xl border border-white/50 bg-white/55 p-5 shadow-float backdrop-blur-xl dark:border-white/10 dark:bg-[rgb(23_27_28/0.7)] md:p-7">
      <form onSubmit={onSubmit} className="flex items-end gap-2 rounded-l border border-line-strong bg-surface-raised p-2 focus-within:border-ink">
        <label htmlFor="demo-question" className="sr-only">
          Your question
        </label>
        <textarea
          id="demo-question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void send(question);
            }
          }}
          rows={1}
          maxLength={1000}
          placeholder="Ask a question about the product"
          className="max-h-32 min-h-11 flex-1 resize-none bg-transparent px-2 py-2.5 text-body outline-none placeholder:text-muted [field-sizing:content]"
        />
        <button
          type="submit"
          disabled={pending || !question.trim()}
          aria-label="Ask"
          className="inline-flex size-11 shrink-0 items-center justify-center rounded-pill bg-lime text-[#0d0e0e] transition-transform active:scale-95 disabled:opacity-40"
        >
          <ArrowUp size={18} weight="bold" />
        </button>
      </form>

      {topics.length > 0 && !result && !pending && (
        <div className="mt-4 flex flex-wrap gap-2">
          {topics.slice(0, 5).map((topic) => (
            <button
              key={topic}
              type="button"
              onClick={() => {
                const text = `What should I know about ${topic.toLowerCase()}?`;
                setQuestion(text);
                void send(text);
              }}
              className="rounded-pill border border-line-strong bg-surface-raised/70 px-3 py-1 text-body-s transition-colors hover:bg-surface-raised"
            >
              {topic}
            </button>
          ))}
        </div>
      )}

      <div aria-live="polite" className="mt-5 min-h-[120px]">
        {pending && (
          <p className="flex items-center gap-3 text-body text-muted">
            <span className="relative inline-flex size-2.5">
              <span className="absolute inset-0 animate-ping rounded-pill bg-lime-deep/50" />
              <span className="relative size-2.5 rounded-pill bg-lime-deep" />
            </span>
            Lining up the evidence
          </p>
        )}
        {error && (
          <p className="text-body text-muted">
            {error.isRateLimited
              ? `Too many questions for now. Try again in ${error.retryAfter ?? 30} seconds.`
              : error.isNotReady
                ? "The knowledge base is still loading. Try again shortly."
                : "The service is offline right now, so this demo cannot answer. Everything else on this page still reads correctly."}
          </p>
        )}
        {result && !pending && (
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={result.status} />
              <span className="text-body-s text-muted">{describeReason(result.reason_code)}</span>
            </div>
            {result.answer && <p className="text-[1.0625rem] leading-7 text-pretty">{result.answer}</p>}
            {result.citations.length > 0 && (
              <ol className="flex flex-col gap-1.5">
                {result.citations.slice(0, 3).map((c, i) => (
                  <li key={c.passage_id} className="flex gap-2 text-body-s">
                    <span className="inline-flex size-5 shrink-0 items-center justify-center rounded-xs bg-ink font-mono text-[11px] text-paper">{i + 1}</span>
                    <span className="min-w-0 text-muted">
                      <span className="text-text">{c.title}</span>: &ldquo;{c.passage.length > 140 ? `${c.passage.slice(0, 140)}...` : c.passage}&rdquo;
                    </span>
                  </li>
                ))}
              </ol>
            )}
            <div className="flex flex-wrap items-center gap-3 border-t border-line pt-3 text-body-s text-muted">
              <span className={cn("inline-flex items-center gap-1.5")}>
                <OutcomeGlyph status={result.status} /> {result.model}
              </span>
              <span className="font-mono tabular">{ms(result.latency_ms)}</span>
              {result.conversation_id && (
                <Link href={`/app/ask/${result.conversation_id}`} className="ml-auto inline-flex items-center gap-1 text-text underline underline-offset-4">
                  Continue in the workspace <ArrowUpRight size={14} />
                </Link>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
