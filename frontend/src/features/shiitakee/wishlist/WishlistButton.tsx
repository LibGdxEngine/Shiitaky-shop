"use client";

import { useEffect, useRef } from "react";
import { useWishlistIds } from "./wishlist-store";
import { HeartIcon } from "../ui/icons";
import { EASE_OUT, prefersReducedMotion } from "../home/motion";

/** Navbar heart with a count badge; the badge pops in (scale .5→1) when the count grows. */
export function WishlistButton() {
  const count = useWishlistIds().length;
  const badge = useRef<HTMLSpanElement>(null);
  const previous = useRef(count);

  useEffect(() => {
    const grew = count > previous.current;
    previous.current = count;
    const el = badge.current;
    if (!grew || !el || prefersReducedMotion() || typeof el.animate !== "function") return;
    const pop = el.animate([{ transform: "scale(.5)" }, { transform: "scale(1)" }], { duration: 200, easing: EASE_OUT });
    return () => pop.cancel();
  }, [count]);

  return (
    <a className={`wl${count ? " has-items" : ""}`} href="/wishlist" aria-label={count ? `المفضلة، ${count} منتج` : "المفضلة"}>
      <HeartIcon />
      <span className="cart-count" aria-hidden="true" ref={badge}>
        {count}
      </span>
    </a>
  );
}
