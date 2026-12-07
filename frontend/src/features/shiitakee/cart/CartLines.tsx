"use client";

import { cart, MAX_QTY, type CartLine } from "./cart-store";
import { FreeShippingBar } from "./FreeShippingBar";
import { useShippingCity } from "./shipping-city";
import type { LineState, Quote } from "./useCartQuote";
import { fmt, price, productHref } from "../format";
import { MinusIcon, PlusIcon, TrashIcon } from "../ui/icons";

/** Quantity stepper shared by cart lines and the product page. */
export function QtyStepper({
  value,
  onChange,
  max = MAX_QTY,
  label,
}: {
  value: number;
  onChange: (qty: number) => void;
  max?: number;
  label: string;
}) {
  return (
    <div className="qty" role="group" aria-label={`الكمية: ${label}`}>
      <button type="button" aria-label="زوّد واحد" disabled={value >= max} onClick={() => onChange(value + 1)}>
        <PlusIcon />
      </button>
      <output className="num" aria-live="polite">
        {value}
      </output>
      <button type="button" aria-label="قلّل واحد" disabled={value <= 1} onClick={() => onChange(value - 1)}>
        <MinusIcon />
      </button>
    </div>
  );
}

/** The cart's line items and totals; used by the drawer, the /cart page and checkout. */
export function CartLines({
  lines,
  quote,
  status,
  lineState,
  editable = true,
}: {
  lines: CartLine[];
  quote: Quote | null;
  status: "idle" | "loading" | "ready" | "error";
  lineState: (productId: string) => LineState;
  editable?: boolean;
}) {
  const hasCity = Boolean(useShippingCity());
  const shipping = quote ? price(quote.shipping_fee) : 0;
  return (
    <div className="lines">
      <ul className="line-list">
        {lines.map((line) => {
          const state = lineState(line.product_id);
          const q = quote?.items.find((item) => item.product_id === line.product_id);
          const unit = price(line.unit_price);
          const regular = price(line.regular_price);
          return (
            <li key={line.product_id} className={`line${state === "unavailable" ? " is-off" : ""}`}>
              {/* eslint-disable-next-line @next/next/no-img-element -- a 320px Django rendition */}
              {line.thumb ? <img src={line.thumb} alt="" width={72} height={72} loading="lazy" /> : <span className="line-ph" />}
              <div className="line-info">
                <a className="line-name" href={productHref(line.slug)}>
                  {line.name}
                </a>
                <span className="line-price">
                  <b className="num">{fmt(unit)}</b> ج.م
                  {regular > unit ? (
                    <s>
                      <span className="sr-only">السعر قبل الخصم </span>
                      {fmt(regular)}
                    </s>
                  ) : null}
                </span>
                {state === "unavailable" ? <span className="flag flag--off">غير متاح</span> : null}
                {state === "price-changed" ? <span className="flag">السعر اتغير</span> : null}
              </div>
              <div className="line-side">
                {editable ? (
                  <QtyStepper value={line.qty} label={line.name} onChange={(qty) => cart.setQty(line.product_id, qty)} />
                ) : (
                  <span className="num">× {line.qty}</span>
                )}
                <b className="num line-total">{q ? fmt(price(q.line_total)) : fmt(unit * line.qty)} ج.م</b>
                {editable ? (
                  <button type="button" className="line-rm" aria-label={`احذف ${line.name} من السلة`} onClick={() => cart.remove(line.product_id)}>
                    <TrashIcon />
                  </button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
      <FreeShippingBar quote={quote} />
      <dl className="totals" aria-busy={status === "loading"}>
        <div>
          <dt>المجموع</dt>
          <dd className="num">{quote ? `${fmt(price(quote.subtotal))} ج.م` : "…"}</dd>
        </div>
        <div>
          <dt>الشحن</dt>
          <dd className="num">
            {!quote
              ? "…"
              : quote.shipping_waived
                ? "مجاني"
                : shipping
                  ? `${fmt(shipping)} ج.م`
                  : "بيتحدد عند التأكيد"}
          </dd>
        </div>
        {quote && !hasCity && !quote.shipping_waived ? (
          <p className="totals-note">الشحن بيختلف حسب المدينة؛ اختار مدينتك عشان يتحسب بالظبط.</p>
        ) : null}
        <div className="totals-grand">
          <dt>الإجمالي</dt>
          <dd className="num">{quote ? `${fmt(price(quote.total))} ج.م` : "…"}</dd>
        </div>
      </dl>
      {status === "error" ? <p className="form-err">مش قادرين نحدّث الأسعار دلوقتي. هنحاول تاني.</p> : null}
    </div>
  );
}
