"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { shopTabsApi } from "@/lib/api/store";
import { categoryHref } from "../format";
import type { HomeTab, ProductCardData } from "../types";
import { ArrowIcon } from "../ui/icons";
import { ProductCard } from "../ui/ProductCard";
import { EASE_OUT, fadeOnLoad, prefersReducedMotion } from "./motion";
import { selectShopTab, useShopTab } from "./shop-tab";

/* Non-uniform stagger: quick at the start, tightening as the row fills. */
const DELAYS = [0, 26, 50, 70, 88, 102, 114, 124];
const SKELETONS = 8;

export type ShopTabInfo = Pick<HomeTab, "key" | "label" | "category">;
type TabProducts = Record<string, ProductCardData[]>;

/* One request for every later tab, shared by all callers; a failure clears it so a retry refetches. */
let pending: Promise<TabProducts> | null = null;
export function loadShopTabs(): Promise<TabProducts> {
  pending ??= shopTabsApi.laterTabs().catch((error: unknown) => {
    pending = null;
    throw error;
  });
  return pending;
}

/** Test hook: forget the shared request. */
export function resetShopTabsCache() {
  pending = null;
}

/**
 * The tab strip and grid. Only the first tab's cards are server-rendered (`firstPanel`); the
 * others load from `/shop-tabs` when the shop nears the viewport or a tab is chosen, which keeps
 * them out of the landing page's initial payload.
 */
export function ShopTabs({ tabs, firstPanel }: { tabs: ShopTabInfo[]; firstPanel: React.ReactNode }) {
  const tab = useShopTab();
  const sectionRef = useRef<HTMLDivElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const innerRef = useRef<HTMLDivElement>(null);
  const pillRef = useRef<HTMLDivElement>(null);
  const gridRef = useRef<HTMLDivElement>(null);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const [products, setProducts] = useState<TabProducts | null>(null);
  const [failed, setFailed] = useState(false);

  const index = Math.max(0, tabs.findIndex((t) => t.key === tab.key));
  const current = tabs[index];
  const later = index > 0;
  const cards = later ? products?.[current.key] : undefined;
  /* Which content the grid shows, so the entrance animation and image fades rerun when it changes. */
  const view = !later ? "first" : cards ? "cards" : failed ? "failed" : "loading";

  /* State only changes once the request settles, never synchronously inside an effect. */
  const load = useCallback(() => {
    if (tabs.length < 2) return;
    loadShopTabs().then(
      (data) => {
        setFailed(false);
        setProducts(data);
      },
      () => setFailed(true),
    );
  }, [tabs.length]);
  const retry = () => {
    setFailed(false);
    load();
  };

  /* Fetch early: when the shop comes within reach of the viewport, before anyone clicks a tab. */
  useEffect(() => {
    const el = sectionRef.current;
    if (!el || tabs.length < 2) return;
    if (!("IntersectionObserver" in window)) {
      load();
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          io.disconnect();
          load();
        }
      },
      { rootMargin: "600px 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [load, tabs.length]);

  /* A tab chosen from elsewhere (hero, offer) before the shop came into reach. */
  useEffect(() => {
    if (later && !products && !failed) load();
  }, [later, products, failed, load]);

  /* The active pill is a clipped duplicate of the list, so text colour never lags behind the pill. */
  const placePill = useCallback(() => {
    const inner = innerRef.current;
    const pill = pillRef.current;
    const btn = inner?.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]');
    if (!inner || !pill || !btn) return;
    const b = btn.getBoundingClientRect();
    const i = inner.getBoundingClientRect();
    pill.style.clipPath = `inset(5px ${(i.right - b.right).toFixed(2)}px 5px ${(b.left - i.left).toFixed(2)}px round 999px)`;
  }, []);

  useLayoutEffect(() => {
    placePill();
    gridRef.current?.querySelectorAll("img").forEach(fadeOnLoad);

    /* Keep the active tab in view when the list scrolls on small screens. */
    const wrap = wrapRef.current;
    const btn = buttons.current[index];
    if (wrap && btn && typeof wrap.scrollBy === "function") {
      const b = btn.getBoundingClientRect();
      const w = wrap.getBoundingClientRect();
      if (b.left < w.left + 16 || b.right > w.right - 16) {
        wrap.scrollBy({
          left: b.left + b.width / 2 - (w.left + w.width / 2),
          behavior: prefersReducedMotion() ? "auto" : "smooth",
        });
      }
    }

    if (tab.animate && view !== "loading" && !prefersReducedMotion() && gridRef.current) {
      Array.from(gridRef.current.children).forEach((el, n) => {
        el.animate?.(
          [
            { opacity: 0, transform: "translateY(10px)" },
            { opacity: 1, transform: "none" },
          ],
          { duration: 260, delay: DELAYS[Math.min(n, DELAYS.length - 1)], easing: EASE_OUT, fill: "backwards" },
        );
      });
    }
  }, [tab, index, view, placePill]);

  useEffect(() => {
    const inner = innerRef.current;
    if (!inner) return;
    /* Enable the pill transition only after its first placement, so it never slides in on load. */
    let raf = requestAnimationFrame(() => {
      raf = requestAnimationFrame(() => inner.classList.add("is-ready"));
    });
    /* Tab widths change when the webfont lands or the viewport resizes. */
    document.fonts?.ready.then(placePill);
    const ro = "ResizeObserver" in window ? new ResizeObserver(placePill) : null;
    ro?.observe(inner);
    return () => {
      cancelAnimationFrame(raf);
      ro?.disconnect();
    };
  }, [placePill]);

  if (!current) return null;

  const onKeyDown = (e: React.KeyboardEvent) => {
    const i = buttons.current.indexOf(document.activeElement as HTMLButtonElement);
    if (i < 0) return;
    let next = -1;
    if (e.key === "ArrowLeft") next = (i + 1) % tabs.length; /* RTL: left is forward */
    else if (e.key === "ArrowRight") next = (i - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = tabs.length - 1;
    if (next < 0) return;
    e.preventDefault();
    /* Keyboard-driven changes are instant: no stagger to wait through. */
    selectShopTab(tabs[next].key, false);
    buttons.current[next]?.focus();
  };

  return (
    <div className="shop-tabs" ref={sectionRef}>
      <div className="tabs reveal" ref={wrapRef}>
        <div className="tabs-in" ref={innerRef}>
          <div className="tablist" role="tablist" aria-label="تصفية المنتجات" onKeyDown={onKeyDown}>
            {tabs.map((t, i) => (
              <button
                key={t.key}
                ref={(el) => {
                  buttons.current[i] = el;
                }}
                type="button"
                className="tab"
                id={`tab-${i}`}
                role="tab"
                aria-controls="shop-grid"
                aria-selected={i === index}
                tabIndex={i === index ? 0 : -1}
                onClick={() => selectShopTab(t.key, true)}
              >
                {t.label}
              </button>
            ))}
          </div>
          <div className="tablist tablist--on" aria-hidden="true" ref={pillRef}>
            {tabs.map((t) => (
              <span key={t.key} className="tab">
                {t.label}
              </span>
            ))}
          </div>
        </div>
      </div>
      {/* Panels are keyed per tab, so photos and "added" states never carry over between tabs. */}
      <div
        className="grid reveal"
        id="shop-grid"
        role="tabpanel"
        tabIndex={-1}
        aria-labelledby={`tab-${index}`}
        aria-busy={view === "loading"}
        ref={gridRef}
      >
        {view === "first" && firstPanel}
        {view === "cards" &&
          cards?.map((p) => <ProductCard key={`${current.key}-${p.id}`} product={p} category={current.category?.name} />)}
        {view === "loading" &&
          Array.from({ length: SKELETONS }, (_, n) => <div key={n} className="card card--skeleton" aria-hidden="true" />)}
        {view === "failed" && (
          <p className="grid-error">
            تعذّر تحميل المنتجات.{" "}
            <button type="button" className="lnk" onClick={retry}>
              حاول تاني
            </button>
          </p>
        )}
      </div>
      <div className="grid-more">
        <a className="more lnk" href={current.category ? categoryHref(current.category.slug) : "#categories"}>
          <span>{current.category ? `كل منتجات قسم ${current.category.name}` : "تصفّح كل الأقسام"}</span>
          <ArrowIcon size={16} />
        </a>
      </div>
    </div>
  );
}
