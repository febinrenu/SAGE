"use client";

import { useCallback, useSyncExternalStore } from "react";

import { readLocal, writeLocal } from "./local";

export type ThemePreference = "system" | "light" | "dark";
export type MotionPreference = "system" | "reduced" | "full";
export type Density = "comfortable" | "compact";

export interface Preferences {
  theme: ThemePreference;
  motion: MotionPreference;
  density: Density;
  showDetails: boolean;
  profile: string | null;
}

export const DEFAULT_PREFERENCES: Preferences = {
  theme: "system",
  motion: "system",
  density: "comfortable",
  showDetails: false,
  profile: null,
};

const KEY = "preferences";
let snapshot: Preferences | null = null;

function read(): Preferences {
  if (snapshot === null) {
    snapshot = { ...DEFAULT_PREFERENCES, ...readLocal<Partial<Preferences>>(KEY, {}) };
  }
  return snapshot;
}

function subscribe(onChange: () => void): () => void {
  const handler = (event: Event) => {
    const key = (event as CustomEvent<string>).detail;
    if (event.type === "storage" || key === KEY) {
      snapshot = null;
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

/** Apply theme and motion choices to the document (the inline boot script does this first). */
export function applyPreferences(prefs: Preferences): void {
  const root = document.documentElement;
  const dark =
    prefs.theme === "dark" ||
    (prefs.theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  root.dataset.theme = dark ? "dark" : "light";
  root.dataset.motion = prefs.motion;
  root.dataset.density = prefs.density;
}

export function usePreferences(): [Preferences, (change: Partial<Preferences>) => void] {
  const prefs = useSyncExternalStore(subscribe, read, () => DEFAULT_PREFERENCES);
  const update = useCallback((change: Partial<Preferences>) => {
    const next = { ...read(), ...change };
    writeLocal(KEY, next);
    applyPreferences(next);
  }, []);
  return [prefs, update];
}

/**
 * Runs before first paint (inlined in the document head) so the page never flashes the wrong
 * theme. Mirrors `applyPreferences`; kept tiny and dependency-free.
 */
export const BOOT_SCRIPT = `(function(){try{var p=JSON.parse(localStorage.getItem("sage.v1.${KEY}")||"{}");var t=p.theme||"system";var d=t==="dark"||(t==="system"&&matchMedia("(prefers-color-scheme: dark)").matches);var r=document.documentElement;r.dataset.theme=d?"dark":"light";r.dataset.motion=p.motion||"system";r.dataset.density=p.density||"comfortable";}catch(e){document.documentElement.dataset.theme="light";}})();`;

function subscribeMotion(onChange: () => void): () => void {
  const media = window.matchMedia("(prefers-reduced-motion: reduce)");
  media.addEventListener("change", onChange);
  const unsubscribe = subscribe(onChange);
  return () => {
    media.removeEventListener("change", onChange);
    unsubscribe();
  };
}

function motionAllowed(): boolean {
  const choice = read().motion;
  if (choice === "reduced") return false;
  if (choice === "full") return true;
  return !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** Whether animation may run: the Settings choice wins, otherwise the system preference. */
export function useMotionAllowed(): boolean {
  return useSyncExternalStore(subscribeMotion, motionAllowed, () => false);
}
