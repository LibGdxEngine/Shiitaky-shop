"use client";

import { useEffect, useRef, useState } from "react";
import { cart, type CartProduct } from "./cart-store";
import { CheckIcon } from "../ui/icons";

export function AddToCartButton({
  product,
  label,
  solid = false,
  disabled = false,
  qty = 1,
}: {
  product: CartProduct;
  /** Short name for the button's accessible name. */
  label: string;
  solid?: boolean;
  disabled?: boolean;
  qty?: number;
}) {
  const [added, setAdded] = useState(false);
  const timer = useRef(0);

  /*
   * The hero carousel reuses this button for each slide. Reset "added" when the product
   * changes, during render, so it never shows on another product or comes back when the
   * visitor returns to the first one. Remounting instead would re-announce the button,
   * because it sits inside a live region.
   */
  const [lastProduct, setLastProduct] = useState(product.product_id);
  if (lastProduct !== product.product_id) {
    setLastProduct(product.product_id);
    setAdded(false);
  }

  useEffect(() => () => window.clearTimeout(timer.current), []);

  return (
    <button
      type="button"
      className={`add${solid ? " add--solid" : ""}${added ? " is-added" : ""}`}
      aria-label={`أضف ${label} للسلة`}
      disabled={disabled}
      onClick={() => {
        cart.add(product, qty);
        setAdded(true);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(() => setAdded(false), 1700);
      }}
    >
      <span className="add-idle">أضف للسلة</span>
      {/* Decorative: the live region announces the add. */}
      <span className="add-done" aria-hidden="true">
        <CheckIcon />
        في السلة
      </span>
    </button>
  );
}
