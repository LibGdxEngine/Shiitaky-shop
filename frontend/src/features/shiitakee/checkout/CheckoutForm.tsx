"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { hasAccountHint } from "@/lib/account-hint";
import { describeApiError } from "@/lib/api/errors";
import { storeAccountApi, storeApi } from "@/lib/api/store";
import { CartLines } from "../cart/CartLines";
import { cart, useCartLines } from "../cart/cart-store";
import { shippingCity, useShippingCity } from "../cart/shipping-city";
import { useCartQuote } from "../cart/useCartQuote";
import { arabicFieldErrors, Field, GeoFields, localMobile, mobileError, type Country, type GeoValue } from "../forms/fields";
import { clearCheckoutKey, checkoutKey, newCheckoutKey, saveLastOrder } from "./order-session";

type Errors = Partial<Record<"customer_name" | "address" | "notes" | keyof GeoValue, string>>;

/**
 * Checkout: validated customer form → `POST orders/` (idempotency key from mount, kept until
 * success) → the success page opens WhatsApp. On failure the cart and key are kept, so a retry
 * can never create a second order; a 409 conflict shows the existing order instead (A9).
 */
export function CheckoutForm({ countries }: { countries: Country[] }) {
  const router = useRouter();
  const lines = useCartLines();
  const { quote, status, lineState, hasUnavailable } = useCartQuote(lines);
  const key = useRef("");
  const [name, setName] = useState("");
  const [rawGeo, setRawGeo] = useState<GeoValue>({
    country: countries.some((c) => c.iso2 === "EG") ? "EG" : countries[0]?.iso2 ?? "",
    city: "",
    mobile: "",
  });
  /* The city chosen in the cart estimator carries over until the shopper touches these fields, and
     the city picked here prices the summary's shipping. */
  const savedCity = useShippingCity();
  const [geoTouched, setGeoTouched] = useState(false);
  const savedCountry = countries.find((c) => c.iso2 === savedCity?.country);
  const carried = !geoTouched && !rawGeo.city && savedCity && savedCountry?.cities.some((c) => c.id === savedCity.city);
  const geo: GeoValue = carried ? { ...rawGeo, country: savedCountry!.iso2, city: savedCity.city } : rawGeo;
  const setGeo = (next: GeoValue) => {
    setGeoTouched(true);
    setRawGeo(next);
  };
  useEffect(() => {
    if (geo.city) shippingCity.set({ country: geo.country, city: geo.city });
  }, [geo.country, geo.city]);
  const [address, setAddress] = useState("");
  const [notes, setNotes] = useState("");
  const [website, setWebsite] = useState("");
  const [signedIn, setSignedIn] = useState(false);
  const [saveToProfile, setSaveToProfile] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState("");
  const [conflict, setConflict] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [placed, setPlaced] = useState(false);

  /* Signed-in shoppers get their saved details; fields they already typed win. */
  useEffect(() => {
    if (!hasAccountHint()) return;
    let live = true;
    storeAccountApi
      .profile()
      .then((profile) => {
        if (!live) return;
        setSignedIn(true);
        const country = countries.find((c) => c.iso2 === profile.country);
        setName((v) => v || `${profile.first_name} ${profile.last_name}`.trim());
        setAddress((v) => v || profile.address);
        setRawGeo((v) => ({
          country: v.mobile || v.city ? v.country : country?.iso2 ?? v.country,
          city: v.city || (country && profile.city ? profile.city : ""),
          mobile: v.mobile || localMobile(profile.mobile, country),
        }));
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [countries]);

  if (placed) {
    return (
      <div className="empty panel" role="status">
        <p>اتسجل طلبك، بنفتح واتساب…</p>
      </div>
    );
  }
  if (!lines.length) {
    return (
      <div className="empty panel">
        <p>السلة فاضية، ضيف منتجات الأول.</p>
        <a className="btn btn--green" href="/shop">
          تسوّق المنتجات
        </a>
      </div>
    );
  }

  const validate = (): Errors => {
    const next: Errors = {};
    if (name.trim().length < 2) next.customer_name = "اكتب الاسم بالكامل";
    const mobile = mobileError(geo.mobile, countries.find((c) => c.iso2 === geo.country));
    if (mobile) next.mobile = mobile;
    if (!geo.country) next.country = "اختار الدولة";
    if (!geo.city) next.city = "اختار المدينة";
    if (address.trim().length < 5) next.address = "اكتب العنوان بالتفصيل (الشارع، رقم العمارة، علامة مميزة)";
    return next;
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setFormError("");
    const found = validate();
    setErrors(found);
    if (Object.keys(found).length) return;
    if (hasUnavailable) {
      setFormError("في منتجات غير متاحة في السلة، احذفها الأول.");
      return;
    }
    setSubmitting(true);
    key.current ||= checkoutKey();
    try {
      const order = await storeApi.createOrder({
        idempotency_key: key.current,
        customer_name: name.trim(),
        phone: geo.mobile.replace(/[\s-]/g, ""),
        country: geo.country,
        city: geo.city,
        address: address.trim(),
        notes: notes.trim(),
        items: lines.map((line) => ({ product_id: line.product_id, quantity: line.qty })),
        save_to_profile: signedIn && saveToProfile,
        website,
      });
      saveLastOrder({
        reference: order.reference,
        whatsapp_url: order.whatsapp_url,
        total: order.total,
        count: order.items.reduce((sum, item) => sum + item.quantity, 0),
        subtotal: order.subtotal,
        shipping_fee: order.shipping_fee,
        shipping_waived: order.shipping_waived,
        items: order.items.map((item) => ({ name: item.name, quantity: item.quantity, line_total: item.line_total })),
        opened: false,
      });
      clearCheckoutKey();
      setPlaced(true);
      cart.clear();
      router.push(`/checkout/success?ref=${encodeURIComponent(order.reference)}`);
    } catch (error) {
      setSubmitting(false);
      const failure = describeApiError(error);
      if (failure.code === "idempotency_conflict") {
        setConflict(typeof failure.context?.reference === "string" ? failure.context.reference : "");
        return;
      }
      if (failure.status === 0 || failure.code === "network_error" || failure.code === "timeout") {
        setFormError("مقدرناش نوصل للسيرفر. اتأكد من الإنترنت ودوس «تأكيد الطلب» تاني، مش هيتكرر الطلب.");
        return;
      }
      const fields = arabicFieldErrors(failure.fields);
      setErrors({
        customer_name: fields.customer_name,
        mobile: fields.mobile,
        country: fields.country,
        city: fields.city,
        address: fields.address,
      });
      setFormError(
        failure.status === 429
          ? "طلبات كتير في وقت قصير، استنى دقيقة وجرّب تاني."
          : Object.keys(fields).length
            ? "راجع البيانات المعلّمة بالأحمر."
            : /[؀-ۿ]/.test(failure.message)
              ? failure.message
              : "حصلت مشكلة في تسجيل الطلب، جرّب تاني.",
      );
    }
  };

  if (conflict !== null) {
    return (
      <div className="panel notice" role="alert">
        <h2>الطلب ده اتسجل قبل كده</h2>
        <p>
          السلة اتغيرت بعد ما بعتّ الطلب.
          {conflict ? (
            <>
              {" "}
              رقم الطلب المسجّل: <b className="num" dir="ltr">{conflict}</b>
            </>
          ) : null}
        </p>
        <div className="panel-actions">
          {conflict ? (
            <a className="btn btn--outline" href={`/checkout/success?ref=${encodeURIComponent(conflict)}`}>
              عرض الطلب المسجّل
            </a>
          ) : null}
          <button
            type="button"
            className="btn btn--green"
            onClick={() => {
              key.current = newCheckoutKey();
              setConflict(null);
            }}
          >
            طلب جديد
          </button>
        </div>
      </div>
    );
  }

  return (
    <form className="checkout" onSubmit={submit} noValidate>
      <div className="panel">
        <h2 className="panel-h">بيانات التوصيل</h2>
        <Field label="الاسم بالكامل" error={errors.customer_name}>
          {(props) => <input {...props} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />}
        </Field>
        <GeoFields countries={countries} value={geo} onChange={setGeo} errors={errors} />
        <Field label="العنوان" error={errors.address} hint="الشارع، رقم العمارة والشقة، وعلامة مميزة">
          {(props) => (
            <textarea {...props} rows={3} autoComplete="street-address" value={address} onChange={(e) => setAddress(e.target.value)} />
          )}
        </Field>
        <Field label="ملاحظات (اختياري)">
          {(props) => <textarea {...props} rows={2} maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} />}
        </Field>
        {/* Honeypot: hidden from people and assistive tech; bots that fill it are refused. */}
        <div className="hp" aria-hidden="true">
          <label>
            Website
            <input tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
          </label>
        </div>
        {signedIn ? (
          <label className="check">
            <input type="checkbox" checked={saveToProfile} onChange={(e) => setSaveToProfile(e.target.checked)} />
            احفظ البيانات دي في حسابي
          </label>
        ) : (
          <p className="note">
            عندك حساب؟ <a className="inline-link" href="/login?callbackUrl=/checkout">سجّل دخول</a> عشان نملا البيانات لك.
          </p>
        )}
      </div>
      <aside className="panel">
        <h2 className="panel-h">ملخص الطلب</h2>
        <CartLines lines={lines} quote={quote} status={status} lineState={lineState} editable={false} />
        <a className="more lnk" href="/cart">
          تعديل السلة
        </a>
        <p className="note">الدفع عند الاستلام. هنفتح واتساب بتفاصيل الطلب عشان تبعتها لنا ونأكد معاك.</p>
        {formError ? (
          <p className="form-err" role="alert">
            {formError}
          </p>
        ) : null}
        <button type="submit" className="btn btn--green btn--block" disabled={submitting}>
          {submitting ? "بنسجّل الطلب…" : "تأكيد الطلب وإرساله على واتساب"}
        </button>
      </aside>
    </form>
  );
}
