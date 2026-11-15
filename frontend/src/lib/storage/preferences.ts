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
  // Light is the designed default; dark is a choice in Settings (or "system" to follow the OS).
  theme: "light",
  motion: "system",
  density: "comfortable",
  showDetails: false,
  profile: null,
};

const KEY = "preferences";
/**
 * Version 2: light is the default on every system. Version 1 saved "system" as the theme even
 * when nobody had chosen it, so a version 1 "system" becomes light; a deliberate dark stays.
 */
const VERSION = 2;
let snapshot: Preferences | null = null;

type Stored = Partial<Preferences> & { v?: number };

export function migrate(stored: Stored): Partial<Preferences> {
  const { v, ...rest } = stored;
  if (v !== VERSION && rest.theme === "system") rest.theme = "light";
  return rest;
}

function read(): Preferences {
  if (snapshot === null) {
    snapshot = { ...DEFAULT_PREFERENCES, ...migrate(readLocal<Stored>(KEY, {})) };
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
    writeLocal(KEY, { ...next, v: VERSION });
    applyPreferences(next);
  }, []);
  return [prefs, update];
}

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
