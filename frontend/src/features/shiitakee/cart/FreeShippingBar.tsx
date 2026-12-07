import type { Quote } from "./useCartQuote";
import { fmt, price } from "../format";

/** Progress towards the free-shipping threshold; renders nothing when the offer is off. */
export function FreeShippingBar({ quote }: { quote: Quote | null }) {
  if (!quote || quote.free_shipping_threshold == null || quote.free_shipping_remaining == null) return null;
  const threshold = price(quote.free_shipping_threshold);
  const remaining = price(quote.free_shipping_remaining);
  if (threshold <= 0) return null;
  const reached = remaining <= 0;
  const percent = Math.max(0, Math.min(100, Math.round(((threshold - remaining) / threshold) * 100)));
  return (
    <div className={`freeship${reached ? " is-reached" : ""}`} role="status">
      <p className="freeship-text">
        {reached ? (
          <>مبروك، شحن طلبك مجاني</>
        ) : (
          <>
            باقي <b className="num">{fmt(remaining)}</b> ج.م وتاخد <b>شحن مجاني</b>
          </>
        )}
      </p>
      <div
        className="freeship-track"
        role="progressbar"
        aria-label="التقدم نحو الشحن المجاني"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
      >
        <span style={{ inlineSize: `${percent}%` }} />
      </div>
    </div>
  );
}
