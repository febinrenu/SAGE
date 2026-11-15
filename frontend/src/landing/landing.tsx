"use client";

import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SplitText } from "gsap/SplitText";
import Lenis from "lenis";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";

import type { Theme } from "@/design/tokens";
import { readLocal, writeLocal } from "@/lib/storage/local";
import { useMotionAllowed } from "@/lib/storage/preferences";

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
  const tier = ORDER[Math.min(ORDER.indexOf(detected) + downgrades, ORDER.length - 1)]!;

  useEffect(() => {
    stage.paused = paused;
    stage.invalidate?.();
  }, [paused]);

  // Load the WebGL scene after the first paint, so text is readable before any 3D arrives.
  useEffect(() => {
    if (tier === "static") return;
    const idle = window.requestIdleCallback ?? ((cb: () => void) => window.setTimeout(cb, 200));
    const handle = idle(() => setSceneReady(true));
    return () => (window.cancelIdleCallback ?? window.clearTimeout)(handle as number);
  }, [tier]);

  // Scroll orchestration: chapter progress for the scene and the rail, reveals, smooth scroll.
  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger, SplitText);
    let lenis: Lenis | null = null;
    let tick: ((time: number) => void) | null = null;
    if (!paused) {
      lenis = new Lenis({ autoRaf: false, smoothWheel: true, lerp: 0.11 });
      lenis.on("scroll", ScrollTrigger.update);
      tick = (time: number) => lenis?.raf(time * 1000);
      gsap.ticker.add(tick);
      gsap.ticker.lagSmoothing(0);
    }

    const context = gsap.context(() => {
      const sections = gsap.utils.toArray<HTMLElement>("[data-chapter]");
      sections.forEach((section, index) => {
        ScrollTrigger.create({
          trigger: section,
          start: "top 60%",
          end: "bottom 60%",
          onUpdate: (self) => {
            stage.progress = index + self.progress;
            stage.invalidate?.();
          },
          onToggle: (self) => {
            if (self.isActive) setActive(index);
          },
        });
      });
      ScrollTrigger.create({
        start: 0,
        end: "max",
        onUpdate: (self) => {
          if (progressRef.current) progressRef.current.style.transform = `scaleX(${self.progress})`;
        },
      });
      if (paused) return;
      gsap.utils.toArray<HTMLElement>(".reveal").forEach((element) => {
        gsap.from(element, {
          y: 28,
          opacity: 0,
          duration: 0.9,
          ease: "expo.out",
          scrollTrigger: { trigger: element, start: "top 88%", once: true },
        });
      });
      const title = document.querySelector<HTMLElement>(".hero-title");
      if (title) {
        const split = SplitText.create(title, { type: "lines,chars", mask: "lines" });
        gsap.from(split.chars, { yPercent: 110, opacity: 0, duration: 0.6, ease: "expo.out", stagger: 0.012 });
        gsap.from([".hero-sub", ".hero-cta"], { y: 16, opacity: 0, duration: 0.6, delay: 0.3, ease: "expo.out", stagger: 0.08 });
      }
    });

    return () => {
      context.revert();
      if (tick) gsap.ticker.remove(tick);
      lenis?.destroy();
    };
  }, [paused]);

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
  const onSlow = useCallback(() => setDowngrades((d) => Math.min(d + 1, 3)), []);

  return (
    <div className="landing relative isolate overflow-x-clip">
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-20 bg-[radial-gradient(120%_80%_at_80%_20%,var(--mist)_0%,var(--surface)_55%)]" />
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-10">
        {tier !== "static" && sceneReady ? (
          <StrataScene tier={tier as Exclude<Tier, "static">} strata={Math.max(data.years.length, 4)} theme={theme} running={!paused} onSlow={onSlow} />
        ) : (
          <StaticPoster />
        )}
      </div>
      <a href="#try" className="sr-only z-50 rounded-pill bg-ink px-4 py-2 text-paper focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Skip to the live demo
      </a>
      <TopBar paused={paused} onTogglePause={togglePause} progressRef={progressRef} />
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
