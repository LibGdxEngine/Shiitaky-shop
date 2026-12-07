"use client";

import { useSyncExternalStore } from "react";
import { createLocalStore } from "../local-store";

/**
 * The delivery city the shopper picked, shared by the cart estimator, the quote and checkout.
 * Only ids are kept; the fee always comes from Django's quote.
 */
export interface ShippingCity {
  country: string;
  city: string;
}

function parse(raw: unknown): ShippingCity | null {
  if (!raw || typeof raw !== "object") return null;
  const value = raw as Record<string, unknown>;
  return typeof value.country === "string" && typeof value.city === "string" && value.city
    ? { country: value.country, city: value.city }
    : null;
}

const store = createLocalStore<ShippingCity | null>("sk-ship-city-v1", parse, null);

export const shippingCity = {
  get: store.get,
  set: (value: ShippingCity | null) => {
    const current = store.get();
    if (current?.city === value?.city && current?.country === value?.country) return;
    store.set(value);
  },
};

export const useShippingCity = () => useSyncExternalStore(store.subscribe, store.get, store.getServerSnapshot);
