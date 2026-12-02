"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AddToCartButton } from "../cart/AddToCartButton";
import { blurb, cartProduct, fmt, price, productHref, splitName } from "../format";
import type { HeroProduct } from "../types";
import { ResponsiveImage } from "../ui/ResponsiveImage";
import { useDocumentHidden, useHydrated, useReducedMotion, useReducedMotionChange, useSwap } from "./motion";

/** The product is the hero: a small carousel whose progress bar is also its timer. */
export function HeroCarousel({ products }: { products: HeroProduct[] }) {
  const reduce = useReducedMotion();
  const hydrated = useHydrated();
  /* Invisible edge cases: don't advance while the tab is hidden or the hero is off screen. */
  const tabHidden = useDocumentHidden();
  const [offscreen, setOffscreen] = useState(false);
  /* `target` drives the photo and thumbs at once; `shown` is the text, which swaps 150ms later. */
  const slide = useSwap(0, 150);
  /* null until the visitor decides; then their choice wins over the default. */
  const [choice, setChoice] = useState<boolean | null>(null);
  const ref = useRef<HTMLElement>(null);

  /*
   * Not before hydration: the progress bar is a CSS animation and its `animationend`
   * advances the slide. Started from server HTML, it could finish before React is
   * listening and the carousel would sit on a full bar forever.
   */
  const playing = hydrated && products.length > 1 && (choice ?? !reduce);

  /* Turning reduced motion on always stops the carousel; turning it off never starts it. */
  const onReduceChange = useCallback((on: boolean) => setChoice((prev) => (on ? false : (prev ?? false))), []);
  useReducedMotionChange(onReduceChange);

  /*
   * Only the first slide's photo ships with the page (it is the LCP image). The others are
   * stacked in view, so `loading="lazy"` would still fetch them at once and compete with it;
   * they mount after the page has loaded instead, well before the first 6s advance.
   */
  const [warm, setWarm] = useState(false);
  useEffect(() => {
    const go = () => setWarm(true);
    if (document.readyState === "complete") {
      const t = window.setTimeout(go, 0);
      return () => window.clearTimeout(t);
    }
    window.addEventListener("load", go, { once: true });
    return () => window.removeEventListener("load", go);
  }, []);

  useEffect(() => {
    const el = ref.current;
    if (!el || !("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver(([entry]) => setOffscreen(!entry.isIntersecting), { threshold: 0.35 });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  if (!products.length) return null;

  const show = (i: number, byUser: boolean) => {
    /* The visitor took control: stop auto-advancing. */
    if (byUser) setChoice(false);
    if (i !== slide.target) slide.set(i);
  };

  const active = products[slide.target];
  const product = products[slide.shown];
  const shown = splitName(product.name);
  const label = (p: HeroProduct) => {
    const { title, size } = splitName(p.name);
    return size ? `${title} ${size}` : title;
  };

  const className = [
    /* No entrance animation: the first photo is the LCP element and must paint at once. */
    "showcase",
    playing && "is-playing",
    slide.swapping && "is-swapping",
    tabHidden && "is-hidden",
    offscreen && "is-offscreen",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <section
      ref={ref}
      className={className}
      aria-roledescription="carousel"
      aria-label="منتجات مختارة"
    >
      <div className="sc-stage">
        <div className="sc-media">
          {products.map((p, i) =>
            i !== 0 && !warm && p.id !== active.id ? null : (
            <ResponsiveImage
              key={p.id}
              image={p.hero_image ?? p.thumb}
              /* The frame's real width: full-bleed minus gutters on phones, ~400px beside the rail elsewhere. */
              sizes="(max-width: 520px) calc(100vw - 72px), 400px"
              /* Hidden slides stay out of the accessibility tree. */
              alt={p.id === active.id ? label(p) : ""}
              className={p.id === active.id ? "is-active" : undefined}
              priority={i === 0}
            />
            ),
          )}
          <span className="sc-badge sc-swap" hidden={!product.on_sale || !product.discount_percent}>
            {product.on_sale && product.discount_percent ? `خصم ${product.discount_percent}%` : ""}
          </span>
          {products.length > 1 && (
            <button
              type="button"
              className="sc-play"
              aria-label={playing ? "إيقاف العرض التلقائي" : "تشغيل العرض التلقائي"}
              onClick={() => setChoice(!playing)}
            >
              <svg className="i-pause" aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
                <rect x="5" y="4" width="5" height="16" rx="1.5" />
                <rect x="14" y="4" width="5" height="16" rx="1.5" />
              </svg>
              <svg className="i-play" aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
                <path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5z" />
              </svg>
            </button>
          )}
        </div>
        <div className="sc-rail" role="group" aria-label="اختار منتج">
          {products.map((p, i) => (
            <button
              key={p.id}
              type="button"
              className={`sc-thumb${p.id === active.id ? " is-active" : ""}`}
              aria-label={label(p)}
              aria-pressed={p.id === active.id}
              onClick={() => show(i, true)}
            >
              <ResponsiveImage image={p.hero_image ?? p.thumb} sizes="96px" alt="" />
              {/* The progress bar is the timer: when it finishes, advance. Pausing the bar pauses the carousel. */}
              <span
                className="sc-prog"
                onAnimationEnd={() => {
                  if (playing) show((slide.target + 1) % products.length, false);
                }}
              />
            </button>
          ))}
        </div>
      </div>
      {/* Auto-advance stays silent; once it is stopped, changes are announced. */}
      <div className="sc-info" aria-live={playing ? "off" : "polite"}>
        <div className="sc-swap">
          {product.category_name ? <p className="sc-cat">{product.category_name}</p> : null}
          <h2 className="sc-title">
            <span>{shown.title}</span>
            {shown.size ? <small>{shown.size}</small> : null}
          </h2>
          <p className="sc-blurb">{blurb(product.short_description)}</p>
        </div>
        <div className="sc-buy">
          <div className="sc-price sc-swap">
            <b>{fmt(price(product.price))}</b>
            <i>ج.م</i>
            <s hidden={!product.on_sale}>
              <span className="sr-only">السعر قبل الخصم </span>
              {product.on_sale ? fmt(price(product.regular_price)) : ""}
            </s>
          </div>
          <div className="sc-actions">
            <a className="sc-more lnk" href={productHref(product.slug)}>
              تفاصيل المنتج
            </a>
            <AddToCartButton product={cartProduct(product)} label={shown.title} solid />
          </div>
        </div>
      </div>
    </section>
  );
}
