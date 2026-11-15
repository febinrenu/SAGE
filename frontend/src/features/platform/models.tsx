"use client";

import { ArrowRight, CheckCircle, Key, XCircle } from "@phosphor-icons/react";

import { PageBody, PageHeader, Section } from "@/components/shell/page";
import { Badge, Mono } from "@/components/ui/badges";
import { ErrorState, ScrollRegion, Skeleton } from "@/components/ui/states";
import { useModels, useModelStatus } from "@/lib/api/queries";
import { cn } from "@/lib/cn";
import { ms, number } from "@/lib/format";

export function ModelsView() {
  const models = useModels();
  const status = useModelStatus();
  const keyFor = new Map((status.data?.providers ?? []).map((p) => [p.provider, p]));
  const active = status.data?.active_profiles;

  return (
    <PageBody wide>
      <PageHeader
        title="Models"
        description="Which language models can phrase answers, in what order they are tried, and how they have behaved recently. The decision to answer, clarify, abstain or refuse is made before any model runs; a model only words the answer, and the extractive composer quotes the evidence when none is available."
        meta={
          status.data ? (
            <>
              <Badge tone="ink">answers: {active?.answer ?? "default"}</Badge>
              <Badge>ingestion: {active?.ingest ?? "default"}</Badge>
              <Badge tone={status.data.per_request_selection ? "accent" : "neutral"}>
                per-question choice {status.data.per_request_selection ? "on" : "off"}
              </Badge>
            </>
          ) : undefined
        }
      />

      <Section title="Profiles" description="A profile is a fallback chain: if a provider is down, rate limited or misconfigured, the next one answers.">
        {models.isPending && <Skeleton className="h-60 w-full" />}
        {models.isError && <ErrorState error={models.error} onRetry={() => models.refetch()} />}
        <div className="grid gap-3 lg:grid-cols-2">
          {(models.data?.results ?? [])
            .filter((p) => p.providers.length > 0)
            .map((profile) => (
              <article
                key={profile.profile}
                className={cn("plate flex flex-col gap-4 rounded-l p-5", active?.answer === profile.profile && "ring-2 ring-ink")}
              >
                <header className="flex items-center gap-2">
                  <h3 className="text-title-m">{profile.profile}</h3>
                  {active?.answer === profile.profile && <Badge tone="accent">answering now</Badge>}
                </header>
                <ol className="flex flex-wrap items-center gap-2">
                  {profile.providers.map((p, i) => {
                    const key = keyFor.get(p.provider);
                    const ready = !p.requires_api_key || key?.key_configured;
                    return (
                      <li key={`${p.provider}-${i}`} className="flex items-center gap-2">
                        {i > 0 && <ArrowRight size={14} className="text-muted" aria-label="then" />}
                        <span
                          className={cn(
                            "flex flex-col rounded-m border px-3 py-2",
                            ready ? "border-line-strong bg-surface" : "border-dashed border-line-strong opacity-70",
                          )}
                        >
                          <span className="flex items-center gap-1.5 text-body-s font-medium">
                            {p.provider}
                            {p.requires_api_key &&
                              (key?.key_configured ? (
                                <CheckCircle size={13} weight="fill" className="text-lime-deep" aria-label="key configured" />
                              ) : (
                                <XCircle size={13} weight="fill" className="text-danger" aria-label="no key configured" />
                              ))}
                          </span>
                          <Mono>{p.model}</Mono>
                        </span>
                      </li>
                    );
                  })}
                </ol>
                <div className="flex flex-wrap gap-1.5">
                  {profile.providers
                    .filter((p) => p.kind !== "extractive")
                    .map((p) => {
                      const caps = (p.capabilities ?? {}) as Record<string, unknown>;
                      return (
                        <span key={p.provider} className="text-mono-s text-muted">
                          {p.provider}: {caps.json_schema ? "JSON schema" : "free JSON"}, {caps.seed ? "seeded" : "unseeded"}
                          {typeof caps.max_context === "number" ? `, ${number(caps.max_context)} tokens` : ""}
                        </span>
                      );
                    })}
                </div>
              </article>
            ))}
        </div>
      </Section>

      <Section title="Keys" description="Whether a key is present, never the key itself.">
        {status.isPending && <Skeleton className="h-32 w-full" />}
        {status.isError && <ErrorState error={status.error} />}
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {(status.data?.providers ?? []).map((p) => (
            <li key={p.provider} className="flex items-center gap-3 rounded-m border border-line px-4 py-3">
              <Key size={18} className={p.needs_key ? (p.key_configured ? "text-lime-deep" : "text-danger") : "text-muted"} />
              <span className="min-w-0 flex-1">
                <span className="block text-body-s font-medium">{p.provider}</span>
                <span className="block text-body-s text-muted">
                  {!p.needs_key ? "no key needed" : p.key_configured ? `${p.keys_configured} key${p.keys_configured === 1 ? "" : "s"} set` : "no key set"}
                  {p.optional ? ", optional" : ""}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </Section>

      <Section
        title="Recent outcomes"
        description={`From the last ${status.data?.recent.window ?? 0} answered requests. No provider is called to build this page.`}
      >
        {status.data && status.data.recent.models.length === 0 ? (
          <p className="text-body text-muted">No questions have been answered through the API yet.</p>
        ) : (
          <ScrollRegion label="Recent model outcomes" className="rounded-l border border-line">
            <table className="w-full min-w-[560px] text-body-s">
              <thead className="text-left text-muted">
                <tr>
                  <th className="border-b border-line px-4 py-3 font-normal">Model</th>
                  <th className="border-b border-line px-4 py-3 font-normal">Requests</th>
                  <th className="border-b border-line px-4 py-3 font-normal">Outcomes</th>
                  <th className="border-b border-line px-4 py-3 font-normal">Latency p50</th>
                </tr>
              </thead>
              <tbody>
                {(status.data?.recent.models ?? []).map((m) => (
                  <tr key={m.model} className="border-b border-line last:border-b-0">
                    <td className="px-4 py-3">
                      <Mono className="text-text">{m.model}</Mono>
                    </td>
                    <td className="px-4 py-3 font-mono tabular">{m.requests}</td>
                    <td className="px-4 py-3">
                      <span className="flex flex-wrap gap-1.5">
                        {Object.entries(m.by_status).map(([s, n]) => (
                          <Badge key={s}>
                            {s} {n}
                          </Badge>
                        ))}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono tabular">{ms(m.latency_p50_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollRegion>
        )}
      </Section>
    </PageBody>
  );
}
