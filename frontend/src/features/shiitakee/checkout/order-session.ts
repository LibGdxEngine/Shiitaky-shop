"use client";

import { useMemo, useSyncExternalStore } from "react";

/**
 * Tab-scoped checkout state in sessionStorage: the idempotency key (kept until an order is
 * created, so retries never duplicate) and the last order's WhatsApp hand-off.
 */
const KEY = "sk-checkout-key";
const LAST = "sk-last-order";

export interface LastOrder {
  reference: string;
  whatsapp_url: string;
  total: string;
  count: number;
  opened: boolean;
  /** Receipt details; absent on orders saved before the receipt existed. */
  subtotal?: string;
  shipping_fee?: string;
  shipping_waived?: boolean;
  items?: { name: string; quantity: number; line_total: string }[];
}

function read(name: string): string | null {
  try {
    return window.sessionStorage.getItem(name);
  } catch {
    return null;
  }
}

function write(name: string, value: string | null) {
  try {
    if (value === null) window.sessionStorage.removeItem(name);
    else window.sessionStorage.setItem(name, value);
  } catch {
    // Storage blocked: the in-memory value still works for this page view.
  }
}

export function newCheckoutKey(): string {
  const key = crypto.randomUUID();
  write(KEY, key);
  return key;
}

/** The current key, created on first use. */
export function checkoutKey(): string {
  return read(KEY) || newCheckoutKey();
}

export function clearCheckoutKey() {
  write(KEY, null);
}

export function saveLastOrder(order: LastOrder) {
  write(LAST, JSON.stringify(order));
}

export function lastOrder(reference: string): LastOrder | null {
  try {
    const parsed = JSON.parse(read(LAST) ?? "null") as LastOrder | null;
    return parsed && parsed.reference === reference && typeof parsed.whatsapp_url === "string" ? parsed : null;
  } catch {
    return null;
  }
}

const noSubscribe = () => () => undefined;

/**
 * The last order for `reference`, read after hydration (`undefined` while server-rendering or
 * hydrating, `null` when this tab has no such order).
 */
export function useLastOrder(reference: string): LastOrder | null | undefined {
  const raw = useSyncExternalStore(noSubscribe, () => read(LAST), () => undefined);
  return useMemo(() => (raw === undefined ? undefined : lastOrder(reference)), [raw, reference]);
}

/** Only real WhatsApp hand-off URLs are ever opened. */
export function isWhatsAppUrl(url: string): boolean {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" && (parsed.hostname === "wa.me" || parsed.hostname === "api.whatsapp.com");
  } catch {
    return false;
  }
}
