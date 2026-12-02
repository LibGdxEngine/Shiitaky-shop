"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState } from "react";
import { useCartCount, useLastCartAdd } from "./cart-store";
import { EASE_OUT, prefersReducedMotion } from "../home/motion";

/* The drawer (and the quote call it makes) loads on the first open only. */
const CartDrawer = dynamic(() => import("./CartDrawer"), { ssr: false });

/** Navbar cart. The badge pulses on an add in this tab, not when a saved cart loads. */
export function CartButton() {
  const count = useCartCount();
  const lastAdd = useLastCartAdd();
  const badge = useRef<HTMLSpanElement>(null);
  const [mounted, setMounted] = useState(false);
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);

  useEffect(() => {
    const el = badge.current;
    if (!lastAdd || !el || prefersReducedMotion() || typeof el.animate !== "function") return;
    /* The first item pops the badge in (.5→1); later adds bump it (1→1.12→1). */
    const frames =
      lastAdd.count <= 1
        ? [{ transform: "scale(.5)" }, { transform: "scale(1)" }]
        : [{ transform: "scale(1)" }, { transform: "scale(1.12)" }, { transform: "scale(1)" }];
    const pulse = el.animate(frames, { duration: lastAdd.count <= 1 ? 200 : 180, easing: EASE_OUT });
    return () => pulse.cancel();
  }, [lastAdd]);

  return (
    <>
      <button
        type="button"
        className={`cart${count ? " has-items" : ""}`}
        aria-label={count ? `السلة، ${count} منتج` : "السلة، فاضية"}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => {
          setMounted(true);
          setOpen(true);
        }}
      >
        <svg
          aria-hidden="true"
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M5 8h14l-1.2 11.2a1 1 0 0 1-1 .8H7.2a1 1 0 0 1-1-.8z" />
          <path d="M9 8V6.5a3 3 0 0 1 6 0V8" />
        </svg>
        <span className="cart-label">السلة</span>
        <span className="cart-count" aria-hidden="true" ref={badge}>
          {count}
        </span>
      </button>
      {mounted ? <CartDrawer open={open} onClose={close} /> : null}
    </>
  );
}

/** Polite live region announcing each add; the count keeps two identical adds distinct. */
export function CartAnnouncer() {
  const lastAdd = useLastCartAdd();
  return (
    <div className="sr-only" role="status" aria-live="polite">
      {lastAdd ? `اتضاف «${lastAdd.name}» للسلة. في السلة دلوقتي ${lastAdd.count} منتج` : ""}
    </div>
  );
}
