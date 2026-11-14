"use client";

import { useSyncExternalStore } from "react";

import { readLocal, writeLocal } from "./local";

/**
 * Conversations started in this browser. There are no accounts, so a server-side list would
 * show every visitor's questions to every other visitor; the ids live here instead.
 */
export interface HistoryEntry {
  id: string;
  firstQuestion: string;
  createdAt: string;
  updatedAt: string;
  lastStatus: string;
  turns: number;
}

const KEY = "history";
const MAX = 200;
let cache: HistoryEntry[] | null = null;
const EMPTY: HistoryEntry[] = [];

function read(): HistoryEntry[] {
  if (cache === null) {
    const stored = readLocal<unknown>(KEY, []);
    cache = Array.isArray(stored) ? (stored as HistoryEntry[]).filter((e) => e && typeof e.id === "string") : [];
  }
  return cache;
}

function save(entries: HistoryEntry[]): void {
  cache = entries.slice(0, MAX);
  writeLocal(KEY, cache);
}

function subscribe(onChange: () => void): () => void {
  const handler = (event: Event) => {
    if (event.type === "storage" || (event as CustomEvent<string>).detail === KEY) {
      cache = null;
      onChange();
    }
  };
  window.addEventListener("sage-storage", handler);
  window.addEventListener("storage", handler);
  return () => {
    window.removeEventListener("sage-storage", handler);
    window.removeEventListener("storage", handler);
  };
}

export function useHistory(): HistoryEntry[] {
  return useSyncExternalStore(subscribe, read, () => EMPTY);
}

export function recordTurn(id: string, question: string, status: string): void {
  const now = new Date().toISOString();
  const entries = read();
  const existing = entries.find((e) => e.id === id);
  const updated: HistoryEntry = existing
    ? { ...existing, updatedAt: now, lastStatus: status, turns: existing.turns + 1 }
    : { id, firstQuestion: question.slice(0, 200), createdAt: now, updatedAt: now, lastStatus: status, turns: 1 };
  save([updated, ...entries.filter((e) => e.id !== id)]);
}

export function forgetConversation(id: string): void {
  save(read().filter((e) => e.id !== id));
}

export function clearHistory(): void {
  save([]);
}
