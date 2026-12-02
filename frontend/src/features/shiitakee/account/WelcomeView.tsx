"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { setAccountHint } from "@/lib/account-hint";
import { describeApiError } from "@/lib/api/errors";
import { storeAccountApi } from "@/lib/api/store";
import { Field, GeoFields, mobileError, type Country, type GeoValue, arabicFieldErrors } from "../forms/fields";
import { mergeGuestWishlist } from "./session";

/**
 * The post-sign-in step (also Google's callback target): sets the account hint, merges the guest
 * wishlist, then sends incomplete profiles to /account/complete and everyone else on.
 */
export function WelcomeView({ callbackUrl }: { callbackUrl: string }) {
  const router = useRouter();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setAccountHint();
    let live = true;
    void (async () => {
      await mergeGuestWishlist();
      try {
        const profile = await storeAccountApi.profile();
        if (!live) return;
        router.replace(profile.complete ? callbackUrl : `/account/complete?callbackUrl=${encodeURIComponent(callbackUrl)}`);
      } catch {
        if (live) setFailed(true);
      }
    })();
    return () => {
      live = false;
    };
  }, [callbackUrl, router]);

  return (
    <div className="panel empty" role="status">
      {failed ? (
        <>
          <p>دخلت بنجاح، بس مقدرناش نحمّل حسابك دلوقتي.</p>
          <a className="btn btn--green" href={callbackUrl}>
            كمّل
          </a>
        </>
      ) : (
        <p>أهلاً بيك! بنجهّز حسابك…</p>
      )}
    </div>
  );
}

/**
 * Mobile, country, city and address for shoppers who signed up with Google. Skippable ("بعدين"):
 * checkout is never blocked and asks for whatever is missing.
 */
export function CompleteProfileForm({ countries, callbackUrl }: { countries: Country[]; callbackUrl: string }) {
  const router = useRouter();
  const [names, setNames] = useState({ first_name: "", last_name: "" });
  const [geo, setGeo] = useState<GeoValue>({
    country: countries.some((c) => c.iso2 === "EG") ? "EG" : countries[0]?.iso2 ?? "",
    city: "",
    mobile: "",
  });
  const [address, setAddress] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    storeAccountApi
      .profile()
      .then((profile) => {
        setNames({ first_name: profile.first_name, last_name: profile.last_name });
        if (profile.address) setAddress(profile.address);
      })
      .catch(() => undefined);
  }, []);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (!names.first_name.trim()) found.first_name = "اكتب الاسم الأول";
    if (!names.last_name.trim()) found.last_name = "اكتب اسم العائلة";
    const mobile = mobileError(geo.mobile, countries.find((c) => c.iso2 === geo.country));
    if (mobile) found.mobile = mobile;
    if (!geo.city) found.city = "اختار المدينة";
    if (address.trim().length < 5) found.address = "اكتب العنوان بالتفصيل";
    setErrors(found);
    setFormError("");
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      await storeAccountApi.updateProfile({
        first_name: names.first_name.trim(),
        last_name: names.last_name.trim(),
        mobile: geo.mobile.replace(/[\s-]/g, ""),
        country: geo.country,
        city: geo.city,
        address: address.trim(),
      });
      router.replace(callbackUrl);
    } catch (err) {
      setSaving(false);
      const fields = arabicFieldErrors(describeApiError(err).fields);
      setErrors(fields);
      setFormError(Object.keys(fields).length ? "راجع البيانات المعلّمة بالأحمر." : "مقدرناش نحفظ، جرّب تاني.");
    }
  };

  return (
    <form className="auth-form" onSubmit={submit} noValidate>
      <div className="field-row">
        <Field label="الاسم الأول" error={errors.first_name}>
          {(props) => (
            <input {...props} autoComplete="given-name" value={names.first_name} onChange={(e) => setNames({ ...names, first_name: e.target.value })} />
          )}
        </Field>
        <Field label="اسم العائلة" error={errors.last_name}>
          {(props) => (
            <input {...props} autoComplete="family-name" value={names.last_name} onChange={(e) => setNames({ ...names, last_name: e.target.value })} />
          )}
        </Field>
      </div>
      <GeoFields countries={countries} value={geo} onChange={setGeo} errors={errors} />
      <Field label="العنوان" error={errors.address} hint="الشارع، رقم العمارة والشقة، وعلامة مميزة">
        {(props) => <textarea {...props} rows={3} autoComplete="street-address" value={address} onChange={(e) => setAddress(e.target.value)} />}
      </Field>
      {formError ? (
        <p className="form-err" role="alert">
          {formError}
        </p>
      ) : null}
      <button type="submit" className="btn btn--green btn--block" disabled={saving}>
        {saving ? "بنحفظ…" : "احفظ وكمّل"}
      </button>
      <a className="inline-link auth-skip" href={callbackUrl}>
        بعدين
      </a>
    </form>
  );
}
