"use client";

import { useSyncExternalStore } from "react";

/**
 * The selected shop tab, shared between the tabs and the links elsewhere on the page
 * ("شوف العروض", the navbar, the footer) that jump to the shop with a tab chosen.
 */
export interface ShopTabSelection {
  /** null until a tab is chosen: the first tab is shown. */
  key: string | null;
  /** Pointer-driven changes stagger the grid in; keyboard and link-driven ones are instant. */
  animate: boolean;
}

const INITIAL: ShopTabSelection = { key: null, animate: false };
let selection = INITIAL;
const listeners = new Set<() => void>();

export function selectShopTab(key: string, animate: boolean) {
  if (selection.key === key) return;
  selection = { key, animate };
  listeners.forEach((listener) => listener());
}

/** Back to the first tab (tests, or a fresh page). */
export function resetShopTab() {
  selection = INITIAL;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useShopTab(): ShopTabSelection {
  return useSyncExternalStore(subscribe, () => selection, () => INITIAL);
}
