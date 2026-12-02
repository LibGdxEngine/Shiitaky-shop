"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AddToCartButton } from "../cart/AddToCartButton";
import { QtyStepper } from "../cart/CartLines";
import { cart, MAX_QTY, type CartProduct } from "../cart/cart-store";
import { HeartToggle } from "../wishlist/HeartToggle";

/** Quantity, add to cart, buy now (add, then checkout) and the wishlist heart. */
export function BuyBox({ product, inStock }: { product: CartProduct; inStock: boolean }) {
  const router = useRouter();
  const [qty, setQty] = useState(1);
  return (
    <div className="buy">
      <div className="buy-row">
        <QtyStepper value={qty} onChange={setQty} max={MAX_QTY} label={product.name} />
        <HeartToggle productId={product.product_id} name={product.name} className="heart heart--inline" />
      </div>
      <div className="buy-row">
        <AddToCartButton product={product} label={product.name} qty={qty} solid disabled={!inStock} />
        <button
          type="button"
          className="btn btn--lime buy-now"
          disabled={!inStock}
          onClick={() => {
            cart.add(product, qty);
            router.push("/checkout");
          }}
        >
          اشتري الآن
        </button>
      </div>
    </div>
  );
}
