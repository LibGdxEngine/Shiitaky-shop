"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";

/** Strong ease-out for UI; the built-in keyword curves are too weak. */
export const EASE_OUT = "cubic-bezier(.23,1,.32,1)";

const REDUCE = "(prefers-reduced-motion: reduce)";

/** Live read, for event handlers and effects. */
export function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(REDUCE).matches;
}

function subscribe(onChange: () => void): () => void {
  if (typeof window.matchMedia !== "function") return () => {};
  const mq = window.matchMedia(REDUCE);
  mq.addEventListener("change", onChange);
  return () => mq.removeEventListener("change", onChange);
}

/** For rendering. The server assumes motion is allowed; the client corrects after hydration. */
export function useReducedMotion(): boolean {
  return useSyncExternalStore(subscribe, prefersReducedMotion, () => false);
}

const never = () => () => {};

/**
 * False on the server and during hydration, true afterwards. Anything that depends
 * on React listening (a CSS animation whose `animationend` drives state, say) must
 * wait for this, or the event can fire before there is a listener and be lost.
 */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    never,
    () => true,
    () => false,
  );
}

function subscribeVisibility(onChange: () => void): () => void {
  document.addEventListener("visibilitychange", onChange);
  return () => document.removeEventListener("visibilitychange", onChange);
}

/** True while the tab is in the background, including when the page was opened there. */
export function useDocumentHidden(): boolean {
  return useSyncExternalStore(
    subscribeVisibility,
    () => document.hidden,
    () => false,
  );
}

/** Calls `onChange` whenever the reduced-motion setting flips while the page is open. */
export function useReducedMotionChange(onChange: (reduce: boolean) => void) {
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia(REDUCE);
    const listener = (e: MediaQueryListEvent) => onChange(e.matches);
    mq.addEventListener("change", listener);
    return () => mq.removeEventListener("change", listener);
  }, [onChange]);
}

/**
 * A value whose visible copy trails the real one by `ms`, so the old content can
 * leave before the new content arrives. `target` is right immediately (links,
 * pressed states); `shown` is what the crossfading element renders.
 */
export function useSwap<T>(initial: T, ms: number) {
  const [target, setTarget] = useState(initial);
  const [shown, setShown] = useState(initial);
  const timer = useRef(0);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const set = (value: T) => {
    setTarget(value);
    window.clearTimeout(timer.current);
    if (prefersReducedMotion()) setShown(value);
    else timer.current = window.setTimeout(() => setShown(value), ms);
  };

  return { target, shown, swapping: target !== shown, set };
}

/**
 * Scroll reveals as progressive enhancement: server-rendered content is visible,
 * and only elements still below the fold when the page hydrates are hidden and
 * revealed on scroll. If this never runs, nothing is ever hidden.
 */
export function useScrollReveal(rootRef: React.RefObject<HTMLElement | null>) {
  useEffect(() => {
    const root = rootRef.current;
    if (!root || !("IntersectionObserver" in window)) return;
    const els = Array.from(root.querySelectorAll<HTMLElement>(".reveal,[data-stagger]"));

    const io = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const el = entry.target as HTMLElement;
          io.unobserve(el);
          el.classList.remove("is-pending");
          el.classList.add("is-in");
          if (el.hasAttribute("data-stagger") && !prefersReducedMotion()) {
            Array.from(el.children).forEach((child, n) => {
              child.animate?.(
                [
                  { opacity: 0, transform: "translateY(12px)" },
                  { opacity: 1, transform: "none" },
                ],
                /* 280ms each, 40ms apart, capped after the sixth so long lists don't drag. */
                { duration: 280, delay: Math.min(n, 5) * 40, easing: EASE_OUT, fill: "backwards" },
              );
            });
          }
        }
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.05 },
    );

    for (const el of els) {
      if (el.getBoundingClientRect().top > window.innerHeight) {
        el.classList.add("is-pending");
        io.observe(el);
      }
    }

    return () => {
      io.disconnect();
      for (const el of els) el.classList.remove("is-pending");
    };
  }, [rootRef]);
}

/** A photo that is still loading fades in when it lands; one that is already there is left alone. */
export function fadeOnLoad(img: HTMLImageElement | null) {
  if (!img || img.complete) return;
  img.classList.add("is-loading");
  const done = () => img.classList.remove("is-loading");
  img.addEventListener("load", done, { once: true });
  img.addEventListener("error", done, { once: true });
}
