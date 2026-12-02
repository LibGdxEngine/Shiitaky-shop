"use client";

import { useSyncExternalStore } from "react";
import { createLocalStore } from "../local-store";

/**
 * One cart line, as saved in localStorage. Prices are a snapshot for display only: the cart
 * drawer and checkout re-quote them from Django, which is the only source of truth for totals.
 */
export interface CartLine {
  product_id: string;
  slug: string;
  name: string;
  thumb: string | null;
  /** Decimal strings, as the API sends them. */
  unit_price: string;
  regular_price: string;
  qty: number;
}

export type CartProduct = Omit<CartLine, "qty">;

/** Matches the default `StoreSettings.order_max_items`; the server enforces the real limit. */
export const MAX_QTY = 20;

const clamp = (qty: number, max: number) => Math.min(max, Math.max(1, Math.floor(qty) || 1));

function parseLines(raw: unknown): CartLine[] {
  if (!Array.isArray(raw)) return [];
  return raw.flatMap((line) => {
    if (!line || typeof line !== "object") return [];
    const l = line as Record<string, unknown>;
    if (typeof l.product_id !== "string" || typeof l.name !== "string") return [];
    return [{
      product_id: l.product_id,
      slug: typeof l.slug === "string" ? l.slug : "",
      name: l.name,
      thumb: typeof l.thumb === "string" ? l.thumb : null,
      unit_price: String(l.unit_price ?? "0"),
      regular_price: String(l.regular_price ?? l.unit_price ?? "0"),
      qty: clamp(Number(l.qty), MAX_QTY),
    }];
  });
}

const EMPTY: CartLine[] = [];
const lines = createLocalStore<CartLine[]>("sk-cart-v1", parseLines, EMPTY);

/** The last add, for the polite live region. `seq` makes two identical adds announce twice. */
export interface CartAdd {
  name: string;
  count: number;
  seq: number;
}
let lastAdd: CartAdd | null = null;
const addListeners = new Set<() => void>();

export const cartCount = (items: CartLine[]) => items.reduce((sum, line) => sum + line.qty, 0);

export const cart = {
  lines: () => lines.get(),
  add(product: CartProduct, qty = 1, max = MAX_QTY) {
    const current = lines.get();
    const existing = current.find((line) => line.product_id === product.product_id);
    const next = existing
      ? current.map((line) => (line === existing ? { ...line, ...product, qty: clamp(line.qty + qty, max) } : line))
      : [...current, { ...product, qty: clamp(qty, max) }];
    lines.set(next);
    lastAdd = { name: product.name, count: cartCount(next), seq: (lastAdd?.seq ?? 0) + 1 };
    addListeners.forEach((listener) => listener());
  },
  setQty(productId: string, qty: number, max = MAX_QTY) {
    lines.set(lines.get().map((line) => (line.product_id === productId ? { ...line, qty: clamp(qty, max) } : line)));
  },
  remove(productId: string) {
    lines.set(lines.get().filter((line) => line.product_id !== productId));
  },
  clear() {
    lines.set([]);
  },
  /** Refreshes the display snapshot (prices, name, slug) from a server quote; quantities stay. */
  applyQuote(quoted: QuotedLine[]) {
    const byId = new Map(quoted.map((q) => [q.product_id, q]));
    let changed = false;
    const next = lines.get().map((line) => {
      const q = byId.get(line.product_id);
      if (!q || !q.available || q.price == null) return line;
      const updated = {
        ...line,
        unit_price: q.price,
        regular_price: q.regular_price ?? q.price,
        name: q.name ?? line.name,
        slug: q.slug ?? line.slug,
      };
      if (updated.unit_price !== line.unit_price || updated.regular_price !== line.regular_price
        || updated.name !== line.name || updated.slug !== line.slug) {
        changed = true;
        return updated;
      }
      return line;
    });
    if (changed) lines.set(next);
  },
};

/** The fields of a `cart/quote/` line the cart snapshot cares about. */
export interface QuotedLine {
  product_id: string;
  available: boolean;
  price: string | null;
  regular_price: string | null;
  name: string | null;
  slug: string | null;
}

export function useCartLines(): CartLine[] {
  return useSyncExternalStore(lines.subscribe, lines.get, lines.getServerSnapshot);
}

export function useCartCount(): number {
  return cartCount(useCartLines());
}

function subscribeAdds(listener: () => void) {
  addListeners.add(listener);
  return () => addListeners.delete(listener);
}

export function useLastCartAdd(): CartAdd | null {
  return useSyncExternalStore(subscribeAdds, () => lastAdd, () => null);
}
