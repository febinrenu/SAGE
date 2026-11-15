/**
 * Scroll orchestration for the landing page: smooth scrolling, chapter progress for the scene
 * and the index rail, and reveals. Loaded after the first paint (it carries GSAP and Lenis), so
 * the page is readable and interactive before any of it arrives.
 */
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";

import { stage } from "./store";

interface Options {
  paused: boolean;
  onChapter: (index: number) => void;
  progressBar: HTMLElement | null;
}

export function startOrchestra({ paused, onChapter, progressBar }: Options): () => void {
  gsap.registerPlugin(ScrollTrigger);
  let lenis: Lenis | null = null;
  let tick: ((time: number) => void) | null = null;
  if (!paused) {
    // anchors: chapter links glide to their section instead of jumping past the smooth scroller.
    lenis = new Lenis({ autoRaf: false, smoothWheel: true, lerp: 0.11, anchors: true });
    lenis.on("scroll", ScrollTrigger.update);
    tick = (time: number) => lenis?.raf(time * 1000);
    gsap.ticker.add(tick);
    gsap.ticker.lagSmoothing(0);
  }

  const context = gsap.context(() => {
    gsap.utils.toArray<HTMLElement>("[data-chapter]").forEach((section, index) => {
      ScrollTrigger.create({
        trigger: section,
        start: "top 60%",
        end: "bottom 60%",
        onUpdate: (self) => {
          stage.progress = index + self.progress;
          stage.invalidate?.();
        },
        onToggle: (self) => {
          if (self.isActive) onChapter(index);
        },
      });
    });
    ScrollTrigger.create({
      start: 0,
      end: "max",
      onUpdate: (self) => {
        if (progressBar) progressBar.style.transform = `scaleX(${self.progress})`;
      },
    });
    if (paused) return;
    const fold = window.innerHeight * 0.88;
    gsap.utils.toArray<HTMLElement>(".reveal").forEach((element) => {
      // Anything already on screen when this loads stays put: no flash of hidden text.
      if (element.getBoundingClientRect().top < fold) return;
      gsap.from(element, {
        y: 28,
        opacity: 0,
        duration: 0.9,
        ease: "expo.out",
        scrollTrigger: { trigger: element, start: "top 88%", once: true },
      });
    });
  });

  return () => {
    context.revert();
    if (tick) gsap.ticker.remove(tick);
    lenis?.destroy();
  };
}
