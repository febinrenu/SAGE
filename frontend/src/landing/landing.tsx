"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";

import type { Theme } from "@/design/tokens";
import { readLocal, writeLocal } from "@/lib/storage/local";
import { useMotionAllowed, usePreferences } from "@/lib/storage/preferences";

import { Arrival, Citations, Close, Conflict, Decision, Measured, Problem, Retrieval, Time, TryIt } from "./chapters/sections";
import { Footer } from "./footer";
import { initialTier, stage, type Tier } from "./stage/store";
import { ChapterSheet, IndexRail, TopBar } from "./nav/landing-nav";
import { StaticPoster } from "./scene/static-poster";
import type { LandingData } from "./types";

const StrataScene = dynamic(() => import("./scene/strata-scene"), { ssr: false });

const ORDER: Tier[] = ["high", "medium", "low", "static"];

let detectedTier: Tier | null = null;
function tierSnapshot(): Tier {
  detectedTier ??= initialTier();
  return detectedTier;
}

function themeSnapshot(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function subscribeTheme(onChange: () => void): () => void {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}

function pausedSnapshot(): boolean {
  return readLocal("landing-paused", false);
}

function subscribePaused(onChange: () => void): () => void {
  const handler = (event: Event) => {
    if ((event as CustomEvent<string>).detail === "landing-paused") onChange();
  };
  window.addEventListener("sage-storage", handler);
  return () => window.removeEventListener("sage-storage", handler);
}

/** Run `callback` once, on the visitor's first scroll, touch, click or key press. */
function afterFirstInteraction(callback: () => void): () => void {
  const events = ["scroll", "pointerdown", "touchstart", "keydown", "wheel"] as const;
  const remove = () => events.forEach((name) => window.removeEventListener(name, onFirst));
  function onFirst() {
    remove();
    callback();
  }
  events.forEach((name) => window.addEventListener(name, onFirst, { passive: true }));
  return remove;
}

export function Landing({ data }: { data: LandingData }) {
  const motionAllowed = useMotionAllowed();
  const detected = useSyncExternalStore(() => () => {}, tierSnapshot, () => "static" as Tier);
  const theme = useSyncExternalStore(subscribeTheme, themeSnapshot, () => "light" as Theme);
  const pausedChoice = useSyncExternalStore(subscribePaused, pausedSnapshot, () => false);
  const [downgrades, setDowngrades] = useState(0);
  const [sceneReady, setSceneReady] = useState(false);
  const [active, setActive] = useState(0);
  const progressRef = useRef<HTMLDivElement>(null);

  const paused = pausedChoice || !motionAllowed;
  const evaluation = data.evaluation;
  // The measured chapter's glass columns are the latest evaluation's own numbers.
  const measures = useMemo(
    () =>
      evaluation
        ? {
            statusAccuracy: evaluation.statusAccuracy,
            answerCorrectness: evaluation.answerCorrectness,
            consistency: evaluation.consistency,
            overRefusal: evaluation.overRefusal,
          }
        : null,
    [evaluation],
  );
  const tier = ORDER[Math.min(ORDER.indexOf(detected) + downgrades, ORDER.length - 1)]!;

  useEffect(() => {
    stage.paused = paused;
    stage.invalidate?.();
  }, [paused]);

  // Load the WebGL scene after the first paint, so text is readable before any 3D arrives.
  useEffect(() => {
    if (tier === "static") return;
    const idle = window.requestIdleCallback ?? ((cb: () => void) => window.setTimeout(cb, 200));
    const cancelIdle = window.cancelIdleCallback ?? window.clearTimeout;
    let handle: number | null = null;
    const load = () => {
      handle ??= idle(() => setSceneReady(true)) as number;
    };
    // Phones and small devices keep the still poster until the visitor first scrolls or touches
    // the page, so starting WebGL never competes with the first render on a slow CPU.
    const stopWaiting = tier === "low" ? afterFirstInteraction(load) : (load(), () => {});
    return () => {
      stopWaiting();
      if (handle !== null) cancelIdle(handle);
    };
  }, [tier]);

  // Scroll orchestration (smooth scroll, chapter progress, reveals) arrives after first paint.
  // On low-tier devices it waits for the first interaction; nothing on screen is hidden meanwhile.
  useEffect(() => {
    let stop: (() => void) | null = null;
    let cancelled = false;
    const start = () => {
      void import("./stage/orchestra").then(({ startOrchestra }) => {
        if (cancelled) return;
        stop = startOrchestra({ paused, onChapter: setActive, progressBar: progressRef.current });
      });
    };
    const stopWaiting = detected === "low" ? afterFirstInteraction(start) : (start(), () => {});
    return () => {
      cancelled = true;
      stopWaiting();
      stop?.();
    };
  }, [paused, detected]);

  // Pointer parallax on fine pointers only.
  useEffect(() => {
    if (paused || !window.matchMedia("(pointer: fine)").matches) return;
    const onMove = (event: PointerEvent) => {
      stage.pointerX = (event.clientX / window.innerWidth) * 2 - 1;
      stage.pointerY = (event.clientY / window.innerHeight) * 2 - 1;
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    return () => window.removeEventListener("pointermove", onMove);
  }, [paused]);

  const togglePause = useCallback(() => writeLocal("landing-paused", !pausedChoice), [pausedChoice]);
  const [, updatePreferences] = usePreferences();
  const toggleTheme = useCallback(() => updatePreferences({ theme: theme === "dark" ? "light" : "dark" }), [theme, updatePreferences]);
  const onSlow = useCallback(() => setDowngrades((d) => Math.min(d + 1, 3)), []);

  return (
    <div className="landing relative isolate overflow-x-clip">
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-20 bg-[radial-gradient(120%_80%_at_80%_20%,var(--mist)_0%,var(--surface)_55%)]" />
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-10">
        {tier !== "static" && sceneReady ? (
          <StrataScene tier={tier as Exclude<Tier, "static">} strata={Math.max(data.years.length, 4)} theme={theme} measures={measures} running={!paused} onSlow={onSlow} />
        ) : (
          <StaticPoster theme={theme} />
        )}
      </div>
      {/* Film grain and a soft vignette over the scene, under the text. */}
      <div aria-hidden className="landing-grain pointer-events-none fixed inset-0 -z-[5]" />
      <a href="#try" className="sr-only z-50 rounded-pill bg-ink px-4 py-2 text-paper focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Skip to the live demo
      </a>
      <TopBar paused={paused} onTogglePause={togglePause} theme={theme} onToggleTheme={toggleTheme} progressRef={progressRef} />
      <IndexRail active={active} />
      <ChapterSheet active={active} />
      <main id="main">
        <Arrival />
        <Problem />
        <Time years={data.years} />
        <Conflict resolved={data.conflictsResolved} open={data.conflictsOpen} />
        <Retrieval />
        <Decision />
        <Citations example={data.example} />
        <TryIt topics={data.topics} />
        <Measured evaluation={data.evaluation} />
        <Close />
      </main>
      <Footer />
    </div>
  );
}
