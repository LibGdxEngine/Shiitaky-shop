"use client";

import { useCallback, useEffect, useState } from "react";
import type { components } from "@/lib/api/generated";
import { cart, type CartLine } from "./cart-store";
import { useShippingCity } from "./shipping-city";

export type Quote = components["schemas"]["QuoteResponse"];
export type LineState = "ok" | "unavailable" | "price-changed";

const DEBOUNCE_MS = 250;

/**
 * Re-quotes the cart from Django whenever its products or quantities change (and on mount).
 * Totals always come from the last quote; lines whose price moved since they were added are
 * flagged "price-changed" and their snapshot is refreshed, unavailable ones are flagged.
 * The shopper's chosen delivery city is sent too, so shipping is that city's fee.
 */
export function useCartQuote(lines: CartLine[]) {
  const [result, setResult] = useState<{ key: string; quote: Quote | null; failed: boolean }>({
    key: "",
    quote: null,
    failed: false,
  });
  const [changed, setChanged] = useState<Set<string>>(() => new Set());
  const [attempt, setAttempt] = useState(0);
  const city = useShippingCity()?.city ?? "";
  const cartKey = lines.map((line) => `${line.product_id}:${line.qty}`).join(",");
  const key = cartKey ? `${cartKey}@${city}` : "";

  /* The last quote stays visible while a newer one loads; status is derived from the key it answers. */
  const quote = key ? result.quote : null;
  const status: "idle" | "loading" | "ready" | "error" = !key
    ? "idle"
    : result.key !== key
      ? "loading"
      : result.failed
        ? "error"
        : "ready";

  useEffect(() => {
    if (!key) return;
    let live = true;
    const timer = window.setTimeout(() => {
      const current = cart.lines();
      const items = current.map((line) => ({ product_id: line.product_id, quantity: line.qty }));
      import("@/lib/api/store")
        .then(({ storeApi }) => storeApi.quote(city ? { items, city } : { items }))
        .then((data) => {
          if (!live) return;
          const moved = new Set<string>();
          for (const q of data.items) {
            const line = current.find((l) => l.product_id === q.product_id);
            if (line && q.available && q.price != null && Number(q.price) !== Number(line.unit_price)) {
              moved.add(q.product_id);
            }
          }
          setChanged((previous) => new Set([...previous, ...moved]));
          setResult({ key, quote: data, failed: false });
          cart.applyQuote(data.items);
        })
        .catch(() => {
          if (live) setResult((previous) => ({ ...previous, key, failed: true }));
        });
    }, DEBOUNCE_MS);
    return () => {
      live = false;
      window.clearTimeout(timer);
    };
  }, [key, city, attempt]);

  const lineState = useCallback(
    (productId: string): LineState => {
      const q = quote?.items.find((item) => item.product_id === productId);
      if (q && (!q.available || !q.in_stock)) return "unavailable";
      if (changed.has(productId)) return "price-changed";
      return "ok";
    },
    [quote, changed],
  );

  const hasUnavailable = lines.some((line) => lineState(line.product_id) === "unavailable");
  const retry = useCallback(() => {
    setResult((previous) => ({ ...previous, key: "" }));
    setAttempt((n) => n + 1);
  }, []);

  return { quote, status, lineState, hasUnavailable, retry };
}
