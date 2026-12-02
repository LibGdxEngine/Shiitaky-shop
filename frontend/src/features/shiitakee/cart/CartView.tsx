"use client";

import { CartLines } from "./CartLines";
import { useCartLines } from "./cart-store";
import { useCartQuote } from "./useCartQuote";

/** The /cart page: the same lines and quote as the drawer, with room to review. */
export function CartView() {
  const lines = useCartLines();
  const { quote, status, lineState, hasUnavailable } = useCartQuote(lines);

  if (!lines.length) {
    return (
      <div className="empty panel">
        <p>السلة فاضية.</p>
        <a className="btn btn--green" href="/shop">
          تسوّق المنتجات
        </a>
      </div>
    );
  }
  return (
    <div className="panel">
      <CartLines lines={lines} quote={quote} status={status} lineState={lineState} />
      {hasUnavailable ? <p className="form-err">احذف المنتجات غير المتاحة عشان تكمل الطلب.</p> : null}
      <div className="panel-actions">
        <a className={`btn btn--green${hasUnavailable ? " is-disabled" : ""}`} href="/checkout" aria-disabled={hasUnavailable}>
          إتمام الطلب
        </a>
        <a className="more lnk" href="/shop">
          كمّل تسوّق
        </a>
      </div>
    </div>
  );
}
