"use client";

import { storeAccountApi } from "@/lib/api/store";
import { wishlist } from "./wishlist-store";

/**
 * Mirrors a local toggle to the signed-in account; on failure the local change is undone.
 * Loaded lazily by HeartToggle, only when the account hint is set.
 */
export async function syncWishlistToggle(productId: string, saved: boolean): Promise<void> {
  try {
    if (saved) await storeAccountApi.addToWishlist(productId);
    else await storeAccountApi.removeFromWishlist(productId);
  } catch {
    if (wishlist.has(productId) === saved) wishlist.toggle(productId);
  }
}
