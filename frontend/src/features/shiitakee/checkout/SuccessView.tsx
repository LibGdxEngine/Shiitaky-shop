"use client";

import { useEffect } from "react";
import { WhatsAppIcon } from "../ui/icons";
import { fmt, price } from "../format";
import { isWhatsAppUrl, saveLastOrder, useLastOrder } from "./order-session";

/**
 * Owns the WhatsApp hand-off: on the first visit after checkout it marks the order opened and
 * navigates this tab to the server-built wa.me URL (no popup blocker, no race). Coming back
 * (Back button) shows the reference and a button to open WhatsApp again.
 */
export function SuccessView({ reference, whatsapp }: { reference: string; whatsapp: string }) {
  const saved = useLastOrder(reference);
  const checked = saved !== undefined;
  const order = saved ?? null;

  useEffect(() => {
    if (saved && !saved.opened && isWhatsAppUrl(saved.whatsapp_url)) {
      saveLastOrder({ ...saved, opened: true });
      window.location.assign(saved.whatsapp_url);
    }
  }, [saved]);

  const fallback = whatsapp
    ? `https://wa.me/${whatsapp}?text=${encodeURIComponent(`طلب رقم ${reference}`)}`
    : "";
  const href = order && isWhatsAppUrl(order.whatsapp_url) ? order.whatsapp_url : fallback;

  return (
    <div className="panel success">
      <div className="success-mark" aria-hidden="true">✓</div>
      <h1>اتسجل طلبك</h1>
      <p>
        رقم الطلب: <b className="num ref" dir="ltr">{reference}</b>
      </p>
      {order ? (
        <p className="note">
          {fmt(order.count)} منتج · الإجمالي <b className="num">{fmt(price(order.total))}</b> ج.م · الدفع عند الاستلام
        </p>
      ) : null}
      <p className="note">
        {order
          ? "لو واتساب ما اتفتحش، دوس على الزرار وابعت لنا رسالة الطلب عشان نأكد معاك."
          : "ابعت لنا رقم الطلب على واتساب عشان نأكد معاك."}
      </p>
      {checked && href ? (
        <a className="btn btn--green btn--wa" href={href}>
          <WhatsAppIcon />
          ابعت الطلب على واتساب
        </a>
      ) : null}
      <a className="more lnk" href="/shop">
        كمّل تسوّق
      </a>
    </div>
  );
}
