"use client";

import { ArrowRight, ArrowUp, ArrowsClockwise, BookOpenText, Lightbulb, Stop } from "@phosphor-icons/react";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { Badge, OutcomeGlyph, StatusBadge } from "@/components/ui/badges";
import { Button, buttonClass } from "@/components/ui/button";
import { CopyButton } from "@/components/ui/copy-button";
import { Drawer } from "@/components/ui/overlay";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { askResponseSchema, type ValidatedAskResponse } from "@/lib/api/ask-schema";
import { ApiError } from "@/lib/api/errors";
import { ask, useConversation, useExamples, useModels, useModelStatus, useOverview } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { date, describeReason, docType, outcomeHelp } from "@/lib/format";
import { forgetConversation, recordTurn } from "@/lib/storage/history";
import { usePreferences } from "@/lib/storage/preferences";

import { PassageDrawer, type PassageTarget } from "./passage-drawer";
import { ConflictCard, ResponseCard } from "./response-card";

const MAX_CHARS = 1000;

interface Turn {
  key: string;
  question: string;
  state: "pending" | "done" | "error" | "legacy";
  response?: ValidatedAskResponse;
  error?: ApiError;
  /** Outcome of a turn recorded before full responses were stored. */
  legacy?: { status: string; answer: string | null; reasonCode: string };
}

function PendingCard({ question }: { question: string }) {
  return (
    <div className="plate rounded-l p-5 md:p-6" aria-busy="true">
      <div className="mb-4 flex items-center gap-2 text-body-s text-muted">
        <span className="relative inline-flex size-2.5">
          <span className="absolute inset-0 animate-ping rounded-pill bg-ink/40" />
          <span className="relative inline-flex size-2.5 rounded-pill bg-ink" />
        </span>
        Weighing the evidence for &ldquo;{question.length > 80 ? `${question.slice(0, 80)}...` : question}&rdquo;
      </div>
      <Skeleton className="h-4 w-11/12" />
      <Skeleton className="mt-2 h-4 w-9/12" />
      <div className="mt-5 grid gap-2 md:grid-cols-2">
        <Skeleton className="h-20" />
        <Skeleton className="h-20" />
      </div>
    </div>
  );
}

const OUTCOME_TONE: Record<string, string> = {
  answered: "bg-answered text-answered-ink",
  clarify: "bg-clarify text-clarify-ink",
  abstained: "bg-abstained text-abstained-ink",
  refused: "bg-refused text-refused-ink",
};

const TIPS = [
  "Ask one thing at a time, in your own words.",
  "If the answer depends on your plan or country, say which; otherwise you will be asked.",
  "Follow-up questions keep the context, so “and on the other plan?” works.",
];

/**
 * Questions to try. The backend builds them from the knowledge base and keeps only those that
 * really behave as described, so a first click always shows what the caption promises.
 */
function ExampleQuestions({ onAsk }: { onAsk: (text: string) => void }) {
  const examples = useExamples();
  if (examples.isError) return null;
  const rows = examples.data?.results ?? [];
  if (!examples.isPending && rows.length === 0) return null;
  return (
    <section aria-labelledby="examples-heading">
      <h2 id="examples-heading" className="mb-3 text-title-m">
        Not sure where to start? Try one of these
      </h2>
      <ul className="grid gap-3 md:grid-cols-2">
        {examples.isPending &&
          [0, 1, 2, 3].map((i) => (
            <li key={i}>
              <Skeleton className="h-[92px] w-full rounded-m" />
            </li>
          ))}
        {rows.map((example) => (
          <li key={example.question}>
            <button
              type="button"
              onClick={() => onAsk(example.question)}
              className="group flex h-full w-full items-start gap-3 rounded-m border border-line p-4 text-left transition-[background-color,transform,border-color] hover:-translate-y-0.5 hover:border-line-strong hover:bg-surface-raised focus-visible:outline-2 focus-visible:outline-offset-2"
            >
              <span
                className={cn(
                  "mt-0.5 inline-flex size-7 shrink-0 items-center justify-center rounded-s",
                  OUTCOME_TONE[example.expect],
                )}
                aria-hidden
              >
                <OutcomeGlyph status={example.expect} size={11} />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-body font-medium text-pretty">{example.question}</span>
                <span className="mt-1 block text-body-s text-muted text-pretty">Shows {example.shows}.</span>
              </span>
              <ArrowRight
                size={16}
                className="mt-1 shrink-0 text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-text"
                aria-hidden
              />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

function EmptyThread({ onPick, onAsk }: { onPick: (text: string) => void; onAsk: (text: string) => void }) {
  const overview = useOverview();
  const topics = overview.data?.corpus.topics.slice(0, 8) ?? [];
  const outcomes = ["answered", "clarify", "abstained", "refused"] as const;
  return (
    <div className="flex flex-col gap-10 py-6 md:py-12">
      <div className="max-w-[46ch]">
        <h1 className="text-display-l text-balance">Ask the documentation.</h1>
        <p className="mt-4 text-body text-muted text-pretty">
          Every answer cites the exact passage it rests on. When pages disagree you see both sides, and when the
          documentation does not say, it says so instead of guessing.
        </p>
      </div>
      <ExampleQuestions onAsk={onAsk} />
      <div className="rounded-m bg-surface-raised p-4">
        <p className="mb-2 flex items-center gap-2 text-body-s font-medium">
          <Lightbulb size={16} weight="duotone" aria-hidden /> How to get a good answer
        </p>
        <ul className="flex list-disc flex-col gap-1 pl-5 text-body-s text-muted">
          {TIPS.map((tip) => (
            <li key={tip}>{tip}</li>
          ))}
        </ul>
      </div>
      <div>
        <h2 className="mb-3 text-title-m">The four kinds of reply</h2>
      <ul className="grid gap-3 sm:grid-cols-2">
        {outcomes.map((status) => (
          <li key={status} className="flex items-start gap-3 rounded-m border border-line p-4">
            <span
              className={cn(
                "mt-0.5 inline-flex size-7 shrink-0 items-center justify-center rounded-s",
                OUTCOME_TONE[status],
              )}
            >
              <OutcomeGlyph status={status} size={11} />
            </span>
            <span className="text-body-s">
              <StatusBadge status={status} className="!bg-transparent !p-0 !text-text font-medium" />
              <span className="mt-0.5 block text-muted">{outcomeHelp(status)}</span>
            </span>
          </li>
        ))}
      </ul>
      </div>
      {topics.length > 0 && (
        <div>
          <p className="mb-3 text-body-s text-muted">Topics the documentation covers</p>
          <div className="flex flex-wrap gap-2">
            {topics.map((topic) => (
              <button
                key={topic.label}
                type="button"
                onClick={() => onPick(`What should I know about ${topic.label.toLowerCase()}?`)}
                className="rounded-pill border border-line-strong px-3.5 py-1.5 text-body-s transition-[background-color,transform] hover:-translate-y-0.5 hover:bg-surface-raised"
              >
                {topic.label}
                <span className="ml-1.5 font-mono text-mono-s text-muted">{topic.documents}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function EvidencePanel({ turn, onOpen }: { turn: Turn | undefined; onOpen: (t: PassageTarget) => void }) {
  const response = turn?.response;
  if (!response) {
    return (
      <div className="flex flex-col gap-2 p-6 text-body-s text-muted">
        <BookOpenText size={22} weight="duotone" className="text-text" />
        <p>The evidence behind the selected answer appears here: every cited passage in full, and any disagreement.</p>
      </div>
    );
  }
  const factKeys = [...new Set(response.conflicts.map((c) => c.fact_key))];
  return (
    <div className="flex flex-col gap-5 p-5">
      <div className="flex items-center gap-2">
        <StatusBadge status={response.status} />
      </div>
      {response.citations.length === 0 && (
        <p className="text-body-s text-muted">{describeReason(response.reason_code)}. No passage supports an answer here.</p>
      )}
      {response.citations.map((citation, i) => (
        <article key={citation.passage_id} className="flex flex-col gap-2 border-b border-line pb-4 last:border-b-0">
          <header className="flex items-start gap-2">
            <span className="inline-flex size-5 shrink-0 items-center justify-center rounded-xs bg-ink font-mono text-[11px] text-paper">
              {i + 1}
            </span>
            <div className="min-w-0">
              <p className="truncate text-body-s font-medium">{citation.title}</p>
              <p className="text-mono-s text-muted">
                {docType(citation.doc_type)} / {citation.date ? date(citation.date) : "Undated"}
              </p>
            </div>
          </header>
          <blockquote className="border-l-2 border-lime pl-3 text-body-s whitespace-pre-line">{citation.passage}</blockquote>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => onOpen({ docId: citation.doc_id, passageId: citation.passage_id, title: citation.title })}
              className="text-body-s text-muted underline underline-offset-4 hover:text-text"
            >
              Show it in context
            </button>
            <CopyButton
              value={`${citation.title} (${citation.passage_id}): "${citation.passage}"`}
              label="Copy citation"
              confirmation="Citation copied"
              showLabel
            />
          </div>
        </article>
      ))}
      {response.conflicts.length > 0 && (
        <div className="flex flex-col gap-2">
          <p className="text-body-s font-medium">Disagreements</p>
          {response.conflicts.map((conflict) => (
            <ConflictCard key={conflict.fact_key} conflict={conflict} />
          ))}
        </div>
      )}
      {factKeys.length > 0 && (
        <div className="flex flex-col gap-1">
          <p className="text-body-s font-medium">Facts involved</p>
          {factKeys.map((key) => (
            <Link key={key} href={`/app/evidence/facts/${key}`} className="font-mono text-mono-s text-muted underline underline-offset-4 hover:text-text">
              {key}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

/** A countdown started from an event handler: returns the seconds left and a starter. */
function useCountdown(): [number, (seconds: number) => void] {
  const [clock, setClock] = useState<{ deadline: number; now: number } | null>(null);
  useEffect(() => {
    if (!clock) return;
    const timer = setInterval(() => {
      const now = Date.now();
      setClock((c) => (c ? { ...c, now } : c));
      if (now >= clock.deadline) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [clock?.deadline]); // eslint-disable-line react-hooks/exhaustive-deps
  const left = clock ? Math.max(0, Math.ceil((clock.deadline - clock.now) / 1000)) : 0;
  const start = (seconds: number) => {
    const now = Date.now();
    setClock({ deadline: now + seconds * 1000, now });
  };
  return [left, start];
}

export function Assistant({ initialConversationId }: { initialConversationId?: string }) {
  const [prefs] = usePreferences();
  const [conversationId, setConversationId] = useState<string | null>(initialConversationId ?? null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const [passage, setPassage] = useState<PassageTarget | null>(null);
  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const [profile, setProfile] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const [waiting, startWaiting] = useCountdown();
  const sequence = useRef(0);

  const status = useModelStatus();
  const models = useModels();
  const selection = status.data?.per_request_selection === true;
  const profiles = useMemo(() => (models.data?.results ?? []).map((m) => m.profile).filter((p) => p !== "test"), [models.data]);
  const activeProfile = profile ?? prefs.profile;

  // Rebuild a conversation from the server when the page is opened or reloaded.
  const stored = useConversation(initialConversationId ?? null);
  // A disabled query (no conversation to load) stays "pending" in React Query 5: only an actual
  // load counts, or a fresh conversation would never show its welcome screen.
  const loadingStored = Boolean(initialConversationId) && stored.isPending;
  const loadedRef = useRef(false);
  useEffect(() => {
    if (loadedRef.current || !stored.data) return;
    loadedRef.current = true;
    const rebuilt: Turn[] = stored.data.turns.map((turn) => {
      const parsed = askResponseSchema.safeParse(turn.response);
      if (parsed.success) {
        return { key: `t${turn.ordinal}`, question: turn.question, state: "done", response: parsed.data };
      }
      const raw = (turn.response ?? {}) as { answer?: string | null; reason_code?: string };
      return {
        key: `t${turn.ordinal}`,
        question: turn.question,
        state: "legacy",
        legacy: { status: turn.status, answer: raw.answer ?? null, reasonCode: raw.reason_code ?? turn.status },
      };
    });
    setTurns(rebuilt);
    setSelected(rebuilt.length ? rebuilt.length - 1 : null);
  }, [stored.data]);

  useEffect(() => {
    if (stored.error instanceof ApiError && stored.error.isNotFound && initialConversationId) {
      forgetConversation(initialConversationId);
    }
  }, [stored.error, initialConversationId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [turns.length]);

  const pending = turns.some((t) => t.state === "pending");
  const lastResponse = [...turns].reverse().find((t) => t.response)?.response;
  const bound = stored.data?.bound_qualifiers ?? {};

  async function send(question: string) {
    const text = question.trim();
    if (!text || text.length > MAX_CHARS || pending || waiting > 0) return;
    sequence.current += 1;
    const key = `q${sequence.current}`;
    setTurns((all) => [...all, { key, question: text, state: "pending" }]);
    setDraft("");
    setAnnouncement("Working on the answer.");
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const response = await ask({
        question: text,
        conversationId,
        profile: selection ? activeProfile : null,
        signal: controller.signal,
      });
      setTurns((all) => all.map((t) => (t.key === key ? { ...t, state: "done", response } : t)));
      setSelected(null);
      setAnnouncement(`Answer ready: ${response.status}.`);
      const id = response.conversation_id ?? conversationId;
      if (id) {
        if (!conversationId) {
          setConversationId(id);
          window.history.replaceState(null, "", `/app/ask/${id}`);
        }
        recordTurn(id, turns.length ? turns[0]!.question : text, response.status);
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") {
        setTurns((all) => all.filter((t) => t.key !== key));
        setDraft(text);
        setAnnouncement("Cancelled.");
        return;
      }
      const apiError = error instanceof ApiError ? error : new ApiError(0, "offline", "The service could not be reached.", null);
      setTurns((all) => all.map((t) => (t.key === key ? { ...t, state: "error", error: apiError } : t)));
      setDraft(text);
      if (apiError.isRateLimited) startWaiting(apiError.retryAfter ?? 30);
      setAnnouncement(`The question could not be answered: ${apiError.message}`);
    } finally {
      abortRef.current = null;
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void send(draft);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void send(draft);
    }
  }

  function startOver() {
    abortRef.current?.abort();
    setTurns([]);
    setConversationId(null);
    setSelected(null);
    window.history.replaceState(null, "", "/app/ask");
    inputRef.current?.focus();
  }

  const shown = selected !== null ? turns[selected] : [...turns].reverse().find((t) => t.response);
  const conversationGone = stored.error instanceof ApiError && stored.error.isNotFound;
  const tooLong = draft.length > MAX_CHARS;

  return (
    <div className="grid min-h-[calc(100dvh-4rem)] lg:grid-cols-[minmax(0,1fr)_380px]">
      <div className="flex min-w-0 flex-col">
        <div className="mx-auto w-full max-w-[780px] flex-1 px-4 pb-6 pt-6 md:px-8">
          {loadingStored && (
            <div className="flex flex-col gap-4">
              <Skeleton className="h-6 w-1/2" />
              <Skeleton className="h-40 w-full" />
            </div>
          )}
          {conversationGone && (
            <div className="mb-6 flex flex-col items-start gap-3 rounded-l border border-line-strong p-6">
              <p className="text-title-m">This conversation is no longer available</p>
              <p className="text-body text-muted">It was removed from this browser&apos;s history. Start a new one below.</p>
              <Link href="/app/ask" className={buttonClass("ghost", "s")}>
                Start a new conversation
              </Link>
            </div>
          )}
          {stored.isError && !conversationGone && <ErrorState error={stored.error} onRetry={() => stored.refetch()} className="mb-6" />}

          {turns.length === 0 && !loadingStored && <EmptyThread onPick={(text) => { setDraft(text); inputRef.current?.focus(); }} onAsk={(text) => void send(text)} />}

          <ol className="flex flex-col gap-6">
            {turns.map((turn, index) => (
              <li key={turn.key} className="flex flex-col gap-3" onClick={() => turn.response && setSelected(index)}>
                <p className="self-end rounded-l rounded-br-xs bg-ink px-4 py-2.5 text-body text-paper text-pretty max-w-[85%]">
                  {turn.question}
                </p>
                {turn.state === "pending" && <PendingCard question={turn.question} />}
                {turn.state === "error" && turn.error && (
                  <ErrorState
                    error={turn.error}
                    onRetry={turn.error.isRateLimited ? undefined : () => {
                      setTurns((all) => all.filter((t) => t.key !== turn.key));
                      void send(turn.question);
                    }}
                  />
                )}
                {turn.state === "legacy" && turn.legacy && (
                  <div className="plate rounded-l p-5">
                    <StatusBadge status={turn.legacy.status} />
                    {turn.legacy.answer && <p className="mt-3 text-body">{turn.legacy.answer}</p>}
                    <p className="mt-2 text-body-s text-muted">{describeReason(turn.legacy.reasonCode)}</p>
                  </div>
                )}
                {turn.state === "done" && turn.response && (
                  <ResponseCard
                    question={turn.question}
                    response={turn.response}
                    onOpenPassage={setPassage}
                    onChoose={(option) => void send(option)}
                    showDetails={prefs.showDetails}
                    choosing={pending}
                  />
                )}
              </li>
            ))}
          </ol>
          <div ref={endRef} />
        </div>

        <form onSubmit={onSubmit} className="sticky bottom-0 border-t border-line bg-surface/90 px-4 py-3 backdrop-blur-md md:px-8">
          <div className="mx-auto flex max-w-[780px] flex-col gap-2">
            {(Object.keys(bound).length > 0 || conversationId) && turns.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 text-body-s text-muted">
                {Object.entries(bound).map(([dimension, value]) => (
                  <Badge key={dimension} tone="lavender" title="Established earlier in this conversation; follow-ups keep it.">
                    {dimension}: {value}
                  </Badge>
                ))}
                {lastResponse && Object.keys(bound).length === 0 && <span>Follow-up questions keep the context of this conversation.</span>}
                <button type="button" onClick={startOver} className="ml-auto inline-flex items-center gap-1 hover:text-text">
                  <ArrowsClockwise size={14} /> New conversation
                </button>
              </div>
            )}
            <div className="flex items-end gap-2 rounded-l border border-line-strong bg-surface-raised p-2 focus-within:border-ink">
              <label htmlFor="question" className="sr-only">
                Your question
              </label>
              <textarea
                id="question"
                ref={inputRef}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={onKeyDown}
                rows={1}
                placeholder="Ask a question about the product"
                aria-describedby="composer-help"
                aria-invalid={tooLong}
                className="max-h-48 min-h-11 flex-1 resize-none bg-transparent px-2 py-2.5 text-body outline-none placeholder:text-muted [field-sizing:content]"
              />
              {pending ? (
                <Button variant="ink" size="m" onClick={() => abortRef.current?.abort()} aria-label="Stop waiting for the answer">
                  <Stop size={16} weight="fill" /> Stop
                </Button>
              ) : (
                <Button
                  type="submit"
                  variant="primary"
                  size="m"
                  disabled={!draft.trim() || tooLong || waiting > 0}
                  aria-label="Ask"
                >
                  <ArrowUp size={16} weight="bold" />
                </Button>
              )}
            </div>
            <div id="composer-help" className="flex flex-wrap items-center gap-x-4 gap-y-1 px-1 text-mono-s text-muted">
              <span className={cn(tooLong && "text-danger")}>
                {draft.length}/{MAX_CHARS}
              </span>
              <span>Enter to ask, Shift+Enter for a new line</span>
              {waiting > 0 && <span className="text-amber-deep">Too many questions; try again in {waiting} s</span>}
              {selection && profiles.length > 0 && (
                <label className="ml-auto flex items-center gap-2">
                  Model
                  <select
                    value={activeProfile ?? ""}
                    onChange={(event) => setProfile(event.target.value || null)}
                    className="rounded-pill border border-line-strong bg-surface-raised px-2 py-1 text-mono-s text-text"
                  >
                    <option value="">default</option>
                    {profiles.map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
          </div>
        </form>
      </div>

      {shown?.response && (
        <button
          type="button"
          onClick={() => setEvidenceOpen(true)}
          className="fixed bottom-36 right-4 z-30 inline-flex h-11 items-center gap-2 rounded-pill bg-ink px-4 text-body-s text-paper shadow-float lg:hidden"
        >
          <BookOpenText size={16} /> Evidence ({shown.response.citations.length})
        </button>
      )}
      <Drawer open={evidenceOpen} onOpenChange={setEvidenceOpen} title="Evidence" description="Every cited passage in full, and any disagreement.">
        <div className="-mx-6 -my-5">
          <EvidencePanel turn={shown} onOpen={(target) => { setEvidenceOpen(false); setPassage(target); }} />
        </div>
      </Drawer>

      <aside aria-label="Evidence" className="hidden border-l border-line bg-surface-raised/50 lg:block">
        <div className="sticky top-16 max-h-[calc(100dvh-4rem)] overflow-y-auto">
          <EvidencePanel turn={shown} onOpen={setPassage} />
        </div>
      </aside>

      <div aria-live="polite" className="sr-only">
        {announcement}
      </div>
      <PassageDrawer target={passage} onClose={() => setPassage(null)} />
    </div>
  );
}
