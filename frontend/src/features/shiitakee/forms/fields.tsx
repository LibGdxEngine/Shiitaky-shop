"use client";

import { useId } from "react";
import type { components } from "@/lib/api/generated";

export type Country = components["schemas"]["Country"];

/** A labelled control with an inline Arabic error, wired with aria-invalid/aria-describedby. */
export function Field({
  label,
  error,
  hint,
  children,
}: {
  label: string;
  error?: string;
  hint?: string;
  children: (props: { id: string; "aria-invalid"?: true; "aria-describedby"?: string }) => React.ReactNode;
}) {
  const id = useId();
  const describedBy = [error ? `${id}-err` : "", hint ? `${id}-hint` : ""].filter(Boolean).join(" ") || undefined;
  return (
    <div className={`field${error ? " has-error" : ""}`}>
      <label htmlFor={id}>{label}</label>
      {children({ id, "aria-invalid": error ? true : undefined, "aria-describedby": describedBy })}
      {hint ? (
        <small id={`${id}-hint`} className="field-hint">
          {hint}
        </small>
      ) : null}
      {error ? (
        <small id={`${id}-err`} className="field-err">
          {error}
        </small>
      ) : null}
    </div>
  );
}

export interface GeoValue {
  country: string;
  city: string;
  mobile: string;
}

/** "+201012345678" → "01012345678" when the dial code matches the country; else unchanged. */
export function localMobile(e164: string, country?: Country): string {
  if (!e164 || !country) return e164;
  const dial = country.dial_code.replace("+", "");
  const digits = e164.replace(/^\+/, "");
  return digits.startsWith(dial) ? `0${digits.slice(dial.length)}` : e164;
}

/** Returns an Arabic error for an invalid local mobile, or "" when it matches the country's pattern. */
export function mobileError(mobile: string, country?: Country): string {
  const value = mobile.replace(/[\s-]/g, "");
  if (!value) return "اكتب رقم الموبايل";
  if (country?.mobile_pattern) {
    try {
      if (!new RegExp(country.mobile_pattern).test(value)) return "رقم الموبايل غير صحيح، مثال: 01012345678";
    } catch {
      // A bad admin pattern must not block the form; the server validates anyway.
    }
  }
  return "";
}

/**
 * Country, city (only that country's cities, reset when the country changes) and mobile with the
 * country's dial code shown as a prefix. The same fields on sign-up, checkout and the account page.
 */
export function GeoFields({
  countries,
  value,
  onChange,
  errors,
}: {
  countries: Country[];
  value: GeoValue;
  onChange: (next: GeoValue) => void;
  errors: Partial<Record<keyof GeoValue, string>>;
}) {
  const country = countries.find((c) => c.iso2 === value.country);
  return (
    <>
      <Field label="رقم الموبايل" error={errors.mobile}>
        {(props) => (
          <div className="dial">
            <input
              {...props}
              type="tel"
              inputMode="tel"
              autoComplete="tel-national"
              dir="ltr"
              placeholder="01012345678"
              value={value.mobile}
              onChange={(event) => onChange({ ...value, mobile: event.target.value })}
            />
            <span className="dial-code" dir="ltr" aria-hidden="true">
              {country?.dial_code ?? "+"}
            </span>
          </div>
        )}
      </Field>
      <div className="field-row">
        <Field label="الدولة" error={errors.country}>
          {(props) => (
            <select
              {...props}
              autoComplete="country"
              value={value.country}
              onChange={(event) => onChange({ ...value, country: event.target.value, city: "" })}
            >
              <option value="">اختار الدولة</option>
              {countries.map((c) => (
                <option key={c.iso2} value={c.iso2}>
                  {c.name_ar}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="المدينة / المحافظة" error={errors.city}>
          {(props) => (
            <select
              {...props}
              disabled={!country}
              value={value.city}
              onChange={(event) => onChange({ ...value, city: event.target.value })}
            >
              <option value="">{country ? "اختار المدينة" : "اختار الدولة الأول"}</option>
              {country?.cities.map((city) => (
                <option key={city.id} value={city.id}>
                  {city.name_ar}
                </option>
              ))}
            </select>
          )}
        </Field>
      </div>
    </>
  );
}

/** Server field errors (often English) mapped onto Arabic messages for the store forms. */
export function arabicFieldErrors(fields: Record<string, string>): Record<string, string> {
  const known: Record<string, string> = {
    phone: "رقم الموبايل غير صحيح",
    mobile: "رقم الموبايل غير صحيح",
    country: "اختار دولة متاحة",
    city: "اختار مدينة من الدولة دي",
    email: "اكتب إيميل صحيح",
    customer_name: "اكتب الاسم",
    address: "اكتب العنوان",
    first_name: "اكتب الاسم الأول",
    last_name: "اكتب اسم العائلة",
  };
  const out: Record<string, string> = {};
  for (const [name, message] of Object.entries(fields)) {
    const arabic = /[؀-ۿ]/.test(message);
    out[name] = arabic ? message : known[name] ?? "القيمة دي مش صحيحة";
  }
  if (out.phone && !out.mobile) out.mobile = out.phone;
  return out;
}
