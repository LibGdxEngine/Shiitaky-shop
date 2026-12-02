"use client";

import { clearAccountHint, setAccountHint } from "@/lib/account-hint";
import { storeAccountApi } from "@/lib/api/store";
import { wishlist } from "../wishlist/wishlist-store";

const MERGED_KEY = "sk-wishlist-merged";

/**
 * Sends the guest wishlist to the account once per browser session and keeps the returned union
 * locally. Failures are silent: the local list stays and the next session tries again.
 */
export async function mergeGuestWishlist(): Promise<void> {
  try {
    if (window.sessionStorage.getItem(MERGED_KEY)) return;
  } catch {
    // sessionStorage blocked: merge anyway.
  }
  try {
    const merged = await storeAccountApi.mergeWishlist(wishlist.ids());
    wishlist.replace(merged.product_ids);
    try {
      window.sessionStorage.setItem(MERGED_KEY, "1");
    } catch {
      // Ignored: a repeat merge is idempotent.
    }
  } catch {
    // Keep the local list; nothing to roll back.
  }
}

/** Every storefront sign-in success: set the account hint, then merge the guest wishlist. */
export async function afterSignIn(): Promise<void> {
  setAccountHint();
  await mergeGuestWishlist();
}

/** Signs out of NextAuth and clears the hint, so the next page view is a plain guest again. */
export async function signOutStore(callbackUrl = "/"): Promise<void> {
  clearAccountHint();
  try {
    window.sessionStorage.removeItem(MERGED_KEY);
  } catch {
    // Ignored: the next session merges anyway.
  }
  try {
    window.sessionStorage.removeItem(MERGED_KEY);
  } catch {
    // Ignored.
  }
  const { signOut } = await import("next-auth/react");
  await signOut({ callbackUrl });
}
