"use client";

import { useEffect, useRef } from "react";
import { CartLines } from "./CartLines";
import { useCartLines } from "./cart-store";
import { useCartQuote } from "./useCartQuote";
import { CloseIcon } from "../ui/icons";

/**
 * The cart drawer, loaded with next/dynamic on the first open. It re-quotes on open, so totals
 * and "unavailable" flags are always the server's.
 */
export default function CartDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const lines = useCartLines();
  const { quote, status, lineState, hasUnavailable } = useCartQuote(open ? lines : []);
  const panel = useRef<HTMLDivElement>(null);
  const closeBtn = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement as HTMLElement | null;
    closeBtn.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
      if (event.key !== "Tab" || !panel.current) return;
      const focusable = panel.current.querySelectorAll<HTMLElement>("a[href],button:not([disabled])");
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    document.documentElement.classList.add("sk-lock");
    return () => {
      document.removeEventListener("keydown", onKey);
      document.documentElement.classList.remove("sk-lock");
      opener?.focus?.();
    };
  }, [open, onClose]);

  return (
    <div className={`drawer${open ? " is-open" : ""}`} aria-hidden={!open} inert={!open}>
      <div className="drawer-scrim" onClick={onClose} />
      <div className="drawer-panel" role="dialog" aria-modal="true" aria-labelledby="drawer-h" ref={panel}>
        <div className="drawer-head">
          <h2 id="drawer-h">سلة المشتريات</h2>
          <button type="button" className="icon-btn" aria-label="اقفل السلة" onClick={onClose} ref={closeBtn}>
            <CloseIcon />
          </button>
        </div>
        {lines.length ? (
          <>
            <div className="drawer-body">
              <CartLines lines={lines} quote={quote} status={status} lineState={lineState} />
            </div>
            <div className="drawer-foot">
              {hasUnavailable ? <p className="form-err">احذف المنتجات غير المتاحة عشان تكمل الطلب.</p> : null}
              <a className={`btn btn--green${hasUnavailable ? " is-disabled" : ""}`} href="/checkout" aria-disabled={hasUnavailable}>
                إتمام الطلب
              </a>
              <a className="more lnk" href="/cart">
                عرض السلة
              </a>
            </div>
          </>
        ) : (
          <div className="empty">
            <p>السلة فاضية.</p>
            <a className="btn btn--outline" href="/shop">
              تسوّق المنتجات
            </a>
          </div>
        )}
      </div>
    </div>
  );
}
