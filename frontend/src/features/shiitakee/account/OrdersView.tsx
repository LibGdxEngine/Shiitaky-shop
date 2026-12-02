"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { components } from "@/lib/api/generated";
import { describeApiError } from "@/lib/api/errors";
import { storeAccountApi } from "@/lib/api/store";
import { fmt, price } from "../format";

type Summary = components["schemas"]["AccountOrderSummary"];
type Detail = components["schemas"]["AccountOrderDetail"];
type Status = components["schemas"]["OrderStatusEnum"];

const STATUS: Record<Status, string> = {
  new: "جديد",
  confirmed: "اتأكد",
  shipped: "اتشحن",
  delivered: "اتسلّم",
  cancelled: "ملغي",
};

const dateFormat = new Intl.DateTimeFormat("ar-EG-u-nu-latn", { year: "numeric", month: "long", day: "numeric" });

export function StatusPill({ status = "new" }: { status?: Status }) {
  return <span className={`pill pill--${status}`}>{STATUS[status] ?? status}</span>;
}

/** "طلباتي": the shopper's orders, newest first, with a status pill. */
export function OrdersView() {
  const [orders, setOrders] = useState<Summary[] | null>(null);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    storeAccountApi
      .orders(page)
      .then((data) => {
        setOrders((current) => (page === 1 ? data.results : [...(current ?? []), ...data.results]));
        setCount(data.count);
      })
      .catch(() => setFailed(true));
  }, [page]);

  if (failed) return <p className="form-err">مقدرناش نحمّل طلباتك، جرّب تاني.</p>;
  if (!orders) return <p className="note" role="status">بنحمّل طلباتك…</p>;
  if (!orders.length) {
    return (
      <div className="empty panel">
        <p>لسه معملتش طلبات.</p>
        <a className="btn btn--green" href="/shop">
          تسوّق المنتجات
        </a>
      </div>
    );
  }
  return (
    <div className="panel">
      <ul className="orders">
        {orders.map((order) => (
          <li key={order.reference}>
            <a href={`/account/orders/${encodeURIComponent(order.reference)}`}>
              <b className="num" dir="ltr">
                {order.reference}
              </b>
              <span>{dateFormat.format(new Date(order.created_at))}</span>
              <span>{fmt(order.item_count)} منتج</span>
              <span className="num">{fmt(price(order.total ?? "0"))} ج.م</span>
              <StatusPill status={order.status} />
            </a>
          </li>
        ))}
      </ul>
      {orders.length < count ? (
        <button type="button" className="btn btn--outline" onClick={() => setPage(page + 1)}>
          طلبات أقدم
        </button>
      ) : null}
    </div>
  );
}

/** One order: items, totals, delivery details and status. Another user's reference is a 404. */
export function OrderDetailView({ reference }: { reference: string }) {
  const [order, setOrder] = useState<Detail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    storeAccountApi
      .order(reference)
      .then(setOrder)
      .catch((err) => setError(describeApiError(err).status === 404 ? "الطلب ده مش موجود في حسابك." : "مقدرناش نحمّل الطلب."));
  }, [reference]);

  if (error) {
    return (
      <div className="empty panel">
        <p>{error}</p>
        <Link className="btn btn--outline" href="/account/orders">
          كل طلباتي
        </Link>
      </div>
    );
  }
  if (!order) return <p className="note" role="status">بنحمّل الطلب…</p>;
  return (
    <div className="account-grid">
      <div className="panel">
        <div className="order-head">
          <h2 className="panel-h">
            طلب <span className="num" dir="ltr">{order.reference}</span>
          </h2>
          <StatusPill status={order.status} />
        </div>
        <p className="note">{dateFormat.format(new Date(order.created_at))}</p>
        <ul className="line-list">
          {order.items.map((item, i) => (
            <li key={`${item.product_id}-${i}`} className="line line--plain">
              <div className="line-info">
                <span className="line-name">{item.name}</span>
                <span className="line-price">
                  <b className="num">{fmt(price(item.unit_price))}</b> ج.م × {fmt(item.quantity)}
                </span>
              </div>
              <b className="num line-total">{fmt(price(item.line_total))} ج.م</b>
            </li>
          ))}
        </ul>
        <dl className="totals">
          <div>
            <dt>المجموع</dt>
            <dd className="num">{fmt(price(order.subtotal ?? "0"))} ج.م</dd>
          </div>
          <div>
            <dt>الشحن</dt>
            <dd className="num">{fmt(price(order.shipping_fee ?? "0"))} ج.م</dd>
          </div>
          <div className="totals-grand">
            <dt>الإجمالي</dt>
            <dd className="num">{fmt(price(order.total ?? "0"))} ج.م</dd>
          </div>
        </dl>
      </div>
      <aside className="panel">
        <h2 className="panel-h">التوصيل</h2>
        <p>{order.customer_name}</p>
        <p dir="ltr" className="num">
          {order.phone}
        </p>
        <p>
          {order.city_name}، {order.country_name}
        </p>
        <p>{order.address}</p>
        {order.notes ? <p className="note">ملاحظات: {order.notes}</p> : null}
        <Link className="more lnk" href="/account/orders">
          كل طلباتي
        </Link>
      </aside>
    </div>
  );
}
