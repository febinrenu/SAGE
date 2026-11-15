"use client";

import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";

import { askResponseSchema, type ValidatedAskResponse } from "./ask-schema";
import { api, ApiError, unwrap } from "./client";

/**
 * Query keys and hooks for every read the workspace makes. Each hook returns the API's data
 * unchanged: the frontend never re-ranks, re-scores or recomputes a backend judgement.
 */
export const keys = {
  ready: ["ready"] as const,
  overview: ["overview"] as const,
  sourceQuality: ["source-quality"] as const,
  documents: (filters: DocumentFilters) => ["documents", filters] as const,
  document: (id: string) => ["document", id] as const,
  facts: ["facts"] as const,
  fact: (key: string) => ["fact", key] as const,
  conflicts: ["conflicts"] as const,
  changes: ["changes"] as const,
  examples: ["examples"] as const,
  reliability: ["reliability"] as const,
  activity: (days: number) => ["activity", days] as const,
  models: ["models"] as const,
  modelStatus: ["models", "status"] as const,
  evaluations: ["evaluations"] as const,
  evaluation: (run: string) => ["evaluation", run] as const,
  responses: (run: string, filters: ResponseFilters) => ["evaluation", run, "responses", filters] as const,
  report: (run: string) => ["evaluation", run, "report"] as const,
  calibration: (run: string) => ["evaluation", run, "calibration"] as const,
  retrieval: (run: string) => ["evaluation", run, "retrieval"] as const,
  conversation: (id: string) => ["conversation", id] as const,
};

export interface DocumentFilters {
  type?: string;
  dated?: boolean;
  stale?: boolean;
  q?: string;
}

export interface ResponseFilters {
  item_id?: string;
  status?: string;
  level?: string;
  split?: string;
  failed?: boolean;
  page?: number;
  page_size?: number;
}

const retryUnlessClientError = (count: number, error: unknown) =>
  !(error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 429) &&
  count < 2;

export function useReady() {
  return useQuery({
    queryKey: keys.ready,
    queryFn: () => unwrap(api.GET("/api/v1/ready")),
    refetchInterval: 30_000,
    refetchIntervalInBackground: false,
    retry: false,
  });
}

export function useOverview() {
  return useQuery({ queryKey: keys.overview, queryFn: () => unwrap(api.GET("/api/v1/overview")), retry: retryUnlessClientError });
}

export function useSourceQuality() {
  return useQuery({ queryKey: keys.sourceQuality, queryFn: () => unwrap(api.GET("/api/v1/source-quality")), retry: retryUnlessClientError });
}

export function useDocuments(filters: DocumentFilters) {
  return useQuery({
    queryKey: keys.documents(filters),
    queryFn: () => unwrap(api.GET("/api/v1/documents", { params: { query: filters } })),
    placeholderData: keepPreviousData,
    retry: retryUnlessClientError,
  });
}

export function useDocument(id: string | null) {
  return useQuery({
    queryKey: keys.document(id ?? ""),
    queryFn: () => unwrap(api.GET("/api/v1/documents/{doc_id}", { params: { path: { doc_id: id! } } })),
    enabled: Boolean(id),
    retry: retryUnlessClientError,
  });
}

export function useFacts() {
  return useQuery({ queryKey: keys.facts, queryFn: () => unwrap(api.GET("/api/v1/facts")), retry: retryUnlessClientError });
}

export function useFact(key: string) {
  return useQuery({
    queryKey: keys.fact(key),
    queryFn: () => unwrap(api.GET("/api/v1/facts/{key}", { params: { path: { key } } })),
    retry: retryUnlessClientError,
  });
}

export function useConflicts() {
  return useQuery({ queryKey: keys.conflicts, queryFn: () => unwrap(api.GET("/api/v1/conflicts")), retry: retryUnlessClientError });
}

/** Questions to try on an empty conversation, each already checked by the backend. */
export function useExamples() {
  return useQuery({
    queryKey: keys.examples,
    queryFn: () => unwrap(api.GET("/api/v1/examples")),
    retry: retryUnlessClientError,
    staleTime: Infinity,
  });
}

export function useChanges() {
  return useQuery({ queryKey: keys.changes, queryFn: () => unwrap(api.GET("/api/v1/changes")), retry: retryUnlessClientError });
}

export function useReliability() {
  return useQuery({ queryKey: keys.reliability, queryFn: () => unwrap(api.GET("/api/v1/reliability")), retry: retryUnlessClientError });
}

export function useActivity(days: number) {
  return useQuery({
    queryKey: keys.activity(days),
    queryFn: () => unwrap(api.GET("/api/v1/activity", { params: { query: { days } } })),
    retry: retryUnlessClientError,
  });
}

export function useModels() {
  return useQuery({ queryKey: keys.models, queryFn: () => unwrap(api.GET("/api/v1/models")), retry: retryUnlessClientError });
}

export function useModelStatus() {
  return useQuery({ queryKey: keys.modelStatus, queryFn: () => unwrap(api.GET("/api/v1/models/status")), retry: retryUnlessClientError });
}

export function useEvaluations() {
  return useQuery({ queryKey: keys.evaluations, queryFn: () => unwrap(api.GET("/api/v1/evaluations")), retry: retryUnlessClientError });
}

export function useEvaluation(run: string) {
  return useQuery({
    queryKey: keys.evaluation(run),
    queryFn: () => unwrap(api.GET("/api/v1/evaluations/{run_id}", { params: { path: { run_id: run } } })),
    retry: retryUnlessClientError,
  });
}

export function useEvaluationResponses(run: string, filters: ResponseFilters, enabled = true) {
  return useQuery({
    queryKey: keys.responses(run, filters),
    queryFn: () =>
      unwrap(api.GET("/api/v1/evaluations/{run_id}/responses", { params: { path: { run_id: run }, query: filters } })),
    placeholderData: keepPreviousData,
    enabled,
    retry: retryUnlessClientError,
  });
}

export function useReport(run: string) {
  return useQuery({
    queryKey: keys.report(run),
    queryFn: () => unwrap(api.GET("/api/v1/evaluations/{run_id}/report", { params: { path: { run_id: run } } })),
    retry: retryUnlessClientError,
  });
}

export function useCalibration(run: string) {
  return useQuery({
    queryKey: keys.calibration(run),
    queryFn: () => unwrap(api.GET("/api/v1/evaluations/{run_id}/calibration", { params: { path: { run_id: run } } })),
    retry: retryUnlessClientError,
  });
}

export function useRetrieval(run: string) {
  return useQuery({
    queryKey: keys.retrieval(run),
    queryFn: () => unwrap(api.GET("/api/v1/evaluations/{run_id}/retrieval", { params: { path: { run_id: run } } })),
    retry: retryUnlessClientError,
  });
}

export function useConversation(id: string | null) {
  return useQuery({
    queryKey: keys.conversation(id ?? ""),
    queryFn: () =>
      unwrap(api.GET("/api/v1/conversations/{conversation_id}", { params: { path: { conversation_id: id! } } })),
    enabled: Boolean(id),
    retry: retryUnlessClientError,
    staleTime: Infinity,
  });
}

export interface AskInput {
  question: string;
  conversationId?: string | null;
  profile?: string | null;
  signal?: AbortSignal;
}

/** Ask a question. The response is validated before anything renders it. */
export async function ask(input: AskInput): Promise<ValidatedAskResponse> {
  const body = {
    question: input.question,
    ...(input.conversationId ? { conversation_id: input.conversationId } : {}),
    ...(input.profile ? { options: { profile: input.profile, include_trace: false } } : {}),
  };
  const data = await unwrap(api.POST("/api/v1/ask/", { body, signal: input.signal }));
  const parsed = askResponseSchema.safeParse(data);
  if (!parsed.success) {
    throw new ApiError(502, "invalid_response", "The answer arrived in an unexpected shape.", data.request_id ?? null);
  }
  return parsed.data;
}

export function useAsk() {
  return useMutation({ mutationFn: ask, retry: false });
}
