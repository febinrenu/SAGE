import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { clearHistory, forgetConversation, recordTurn, useHistory } from "@/lib/storage/history";
import { readLocal, removeLocal, STORAGE_PREFIX, writeLocal } from "@/lib/storage/local";
import { BOOT_SCRIPT } from "@/lib/storage/boot-script";
import { applyPreferences, DEFAULT_PREFERENCES, migrate, usePreferences } from "@/lib/storage/preferences";

describe("local storage", () => {
  it("round-trips values under a versioned key", () => {
    writeLocal("thing", { a: 1 });
    expect(window.localStorage.getItem(`${STORAGE_PREFIX}thing`)).toBe('{"a":1}');
    expect(readLocal("thing", null)).toEqual({ a: 1 });
    removeLocal("thing");
    expect(readLocal("thing", "fallback")).toBe("fallback");
  });

  it("forgets corrupt values instead of failing", () => {
    window.localStorage.setItem(`${STORAGE_PREFIX}broken`, "{not json");
    expect(readLocal("broken", 7)).toBe(7);
  });
});

describe("conversation history", () => {
  it("records, updates, forgets and clears conversations", () => {
    clearHistory();
    const { result } = renderHook(() => useHistory());
    act(() => recordTurn("c1", "First question", "answered"));
    act(() => recordTurn("c2", "Second question", "clarify"));
    act(() => recordTurn("c1", "Follow-up", "abstained"));
    expect(result.current.map((e) => e.id)).toEqual(["c1", "c2"]);
    expect(result.current[0]).toMatchObject({ firstQuestion: "First question", lastStatus: "abstained", turns: 2 });
    act(() => forgetConversation("c1"));
    expect(result.current.map((e) => e.id)).toEqual(["c2"]);
    act(() => clearHistory());
    expect(result.current).toEqual([]);
  });

  it("truncates long first questions", () => {
    clearHistory();
    recordTurn("c3", "x".repeat(500), "answered");
    const { result } = renderHook(() => useHistory());
    expect(result.current[0]!.firstQuestion).toHaveLength(200);
  });
});

describe("preferences", () => {
  it("applies theme, motion and density to the document", () => {
    applyPreferences({ ...DEFAULT_PREFERENCES, theme: "dark", motion: "reduced", density: "compact" });
    const root = document.documentElement;
    expect(root.dataset.theme).toBe("dark");
    expect(root.dataset.motion).toBe("reduced");
    expect(root.dataset.density).toBe("compact");
  });

  it("persists changes", () => {
    const { result } = renderHook(() => usePreferences());
    act(() => result.current[1]({ density: "compact" }));
    expect(result.current[0].density).toBe("compact");
    expect(readLocal<{ density?: string }>("preferences", {}).density).toBe("compact");
  });
});

describe("light by default on every system", () => {
  afterEach(() => vi.restoreAllMocks());

  function darkSystem() {
    vi.spyOn(window, "matchMedia").mockImplementation(
      (query: string) =>
        ({ matches: query.includes("dark"), media: query, addEventListener: () => {}, removeEventListener: () => {} }) as unknown as MediaQueryList,
    );
  }

  function boot(stored: unknown) {
    if (stored === undefined) window.localStorage.removeItem(`${STORAGE_PREFIX}preferences`);
    else window.localStorage.setItem(`${STORAGE_PREFIX}preferences`, JSON.stringify(stored));
    new Function(BOOT_SCRIPT)();
    return document.documentElement.dataset.theme;
  }

  it("defaults to light", () => {
    expect(DEFAULT_PREFERENCES.theme).toBe("light");
  });

  it("starts light on a dark system for new and earlier visitors", () => {
    darkSystem();
    expect(boot(undefined)).toBe("light");
    expect(boot({ theme: "system", density: "compact" })).toBe("light");
  });

  it("keeps a deliberate choice", () => {
    darkSystem();
    expect(boot({ theme: "dark", v: 2 })).toBe("dark");
    expect(boot({ theme: "dark" })).toBe("dark");
    expect(boot({ theme: "system", v: 2 })).toBe("dark");
  });

  it("migrates saved preferences the same way", () => {
    expect(migrate({ theme: "system" }).theme).toBe("light");
    expect(migrate({ theme: "system", v: 2 }).theme).toBe("system");
    expect(migrate({ theme: "dark", density: "compact" })).toEqual({ theme: "dark", density: "compact" });
  });
});
