"use client";

import { useSyncExternalStore } from "react";
import { hasAccountHint } from "@/lib/account-hint";
import { createLocalStore } from "../local-store";

/**
 * Saved product ids. Guests keep them only here; after sign-in (Phase 6) they are sent to
 * `wishlist/merge` and the returned union replaces this list through `wishlist.replace`.
 */
const MAX_IDS = 100;

function parseIds(raw: unknown): string[] {
  if (!Array.isArray(raw)) return [];
  return [...new Set(raw.filter((id): id is string => typeof id === "string" && id.length > 0))].slice(0, MAX_IDS);
}

const EMPTY: string[] = [];
const ids = createLocalStore<string[]>("sk-wishlist-v1", parseIds, EMPTY);

export const wishlist = {
  ids: () => ids.get(),
  has: (productId: string) => ids.get().includes(productId),
  /** Returns whether the product is saved afterwards. */
  toggle(productId: string): boolean {
    const current = ids.get();
    const saved = current.includes(productId);
    ids.set(saved ? current.filter((id) => id !== productId) : parseIds([...current, productId]));
    return !saved;
  },
  replace(next: string[]) {
    ids.set(parseIds(next));
  },
};

/**
 * A user toggle: local first, then (signed in only) mirrored to the account by the lazily loaded
 * sync module, which rolls the local change back if the server refuses it.
 */
export function toggleWishlist(productId: string): boolean {
  const saved = wishlist.toggle(productId);
  if (hasAccountHint()) void import("./sync").then(({ syncWishlistToggle }) => syncWishlistToggle(productId, saved));
  return saved;
}

export function useWishlistIds(): string[] {
  return useSyncExternalStore(ids.subscribe, ids.get, ids.getServerSnapshot);
}

export function useIsWishlisted(productId: string): boolean {
  return useWishlistIds().includes(productId);
}
