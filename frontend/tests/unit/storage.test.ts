import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { clearHistory, forgetConversation, recordTurn, useHistory } from "@/lib/storage/history";
import { readLocal, removeLocal, STORAGE_PREFIX, writeLocal } from "@/lib/storage/local";
import { applyPreferences, DEFAULT_PREFERENCES, usePreferences } from "@/lib/storage/preferences";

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
