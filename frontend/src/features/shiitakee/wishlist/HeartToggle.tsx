"use client";

import { toggleWishlist, useIsWishlisted } from "./wishlist-store";
import { HeartIcon } from "../ui/icons";

/**
 * Save or unsave a product. The server always renders "not saved" at a fixed size, so the
 * post-hydration update from localStorage only changes colour and never shifts layout. Signed-in
 * shoppers also get the change mirrored to their account (optimistic, rolled back on error).
 */
export function HeartToggle({ productId, name, className = "heart" }: { productId: string; name: string; className?: string }) {
  const saved = useIsWishlisted(productId);
  return (
    <button
      type="button"
      className={className}
      aria-pressed={saved}
      aria-label={`أضف ${name} للمفضلة`}
      onClick={() => toggleWishlist(productId)}
    >
      <HeartIcon />
    </button>
  );
}
