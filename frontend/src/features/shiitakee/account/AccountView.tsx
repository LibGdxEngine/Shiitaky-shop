"use client";

import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";
import type { components } from "@/lib/api/generated";
import { describeApiError } from "@/lib/api/errors";
import { storeAccountApi } from "@/lib/api/store";
import { arabicFieldErrors, Field, GeoFields, localMobile, mobileError, type Country, type GeoValue } from "../forms/fields";
import { signOutStore } from "./session";

type Profile = components["schemas"]["Profile"];

const BANNER_DISMISSED = "sk-verify-dismissed";
const noSubscribe = () => () => undefined;

function readDismissed(): boolean {
  try {
    return window.sessionStorage.getItem(BANNER_DISMISSED) === "1";
  } catch {
    return false;
  }
}

/** Non-blocking "أكد إيميلك": request a code, enter it, the banner goes away. */
export function EmailVerifyBanner({ onVerified }: { onVerified: () => void }) {
  const [step, setStep] = useState<"offer" | "code">("offer");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [closed, setDismissed] = useState(false);
  const dismissedEarlier = useSyncExternalStore(noSubscribe, readDismissed, () => false);

  if (closed || dismissedEarlier) return null;

  const request = async () => {
    setBusy(true);
    setError("");
    try {
      await storeAccountApi.requestEmailVerification();
      setStep("code");
    } catch (err) {
      const failure = describeApiError(err);
      const reason = [failure.fields.non_field_errors, failure.message].find((m) => m && /[؀-ۿ]/.test(m));
      setError(failure.status === 429 ? "طلبت أكواد كتير، جرّب بعد شوية." : reason ?? "مقدرناش نبعت الكود دلوقتي، جرّب بعد دقيقتين.");
    } finally {
      setBusy(false);
    }
  };

  const confirm = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!/^\d{6}$/.test(code.trim())) {
      setError("اكتب الكود المكوّن من 6 أرقام");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await storeAccountApi.confirmEmailVerification(code.trim());
      onVerified();
    } catch {
      setError("الكود غير صحيح أو انتهت صلاحيته.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="notice notice--warn" role="region" aria-label="تأكيد الإيميل">
      <div className="notice-row">
        <p>
          <b>أكد إيميلك.</b> بيحمي حسابك، وبيسمحلك تربط جوجل وتسترجع كلمة السر بسهولة.
        </p>
        <button
          type="button"
          className="icon-btn icon-btn--dark"
          aria-label="إخفاء"
          onClick={() => {
            setDismissed(true);
            try {
              window.sessionStorage.setItem(BANNER_DISMISSED, "1");
            } catch {
              // Ignored.
            }
          }}
        >
          ×
        </button>
      </div>
      {step === "offer" ? (
        <button type="button" className="btn btn--outline btn--sm" onClick={request} disabled={busy}>
          {busy ? "بنبعت…" : "ابعتلي كود"}
        </button>
      ) : (
        <form className="notice-code" onSubmit={confirm} noValidate>
          <Field label="الكود اللي وصلك على الإيميل">
            {(props) => (
              <input
                {...props}
                inputMode="numeric"
                autoComplete="one-time-code"
                dir="ltr"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value)}
              />
            )}
          </Field>
          <div className="notice-actions">
            <button type="submit" className="btn btn--green btn--sm" disabled={busy}>
              {busy ? "بنتأكد…" : "تأكيد"}
            </button>
            <button type="button" className="inline-link" onClick={request} disabled={busy}>
              ابعت الكود تاني
            </button>
          </div>
        </form>
      )}
      {error ? <p className="form-err">{error}</p> : null}
    </div>
  );
}

/** /account: details edit, the email-verify banner, "link Google" and sign-out. */
export function AccountView({ countries, googleEnabled }: { countries: Country[]; googleEnabled: boolean }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [geo, setGeo] = useState<GeoValue>({ country: "EG", city: "", mobile: "" });
  const [address, setAddress] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [status, setStatus] = useState<{ kind: "ok" | "err"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [linkHint, setLinkHint] = useState("");

  useEffect(() => {
    storeAccountApi
      .profile()
      .then((data) => {
        setProfile(data);
        const country = countries.find((c) => c.iso2 === data.country) ?? countries.find((c) => c.iso2 === "EG");
        setFirstName(data.first_name);
        setLastName(data.last_name);
        setGeo({ country: country?.iso2 ?? "", city: data.city ?? "", mobile: localMobile(data.mobile, country) });
        setAddress(data.address);
      })
      .catch(() => setLoadError(true));
  }, [countries]);

  if (loadError) {
    return (
      <div className="empty panel">
        <p>مقدرناش نحمّل بيانات حسابك. ممكن تكون الجلسة خلصت.</p>
        <a className="btn btn--green" href="/login?callbackUrl=%2Faccount">
          ادخل تاني
        </a>
      </div>
    );
  }
  if (!profile) return <p className="note" role="status">بنحمّل حسابك…</p>;

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (!firstName.trim()) found.first_name = "اكتب الاسم الأول";
    if (!lastName.trim()) found.last_name = "اكتب اسم العائلة";
    const mobile = mobileError(geo.mobile, countries.find((c) => c.iso2 === geo.country));
    if (mobile) found.mobile = mobile;
    if (!geo.city) found.city = "اختار المدينة";
    if (address.trim().length < 5) found.address = "اكتب العنوان بالتفصيل";
    setErrors(found);
    setStatus(null);
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      const updated = await storeAccountApi.updateProfile({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        mobile: geo.mobile.replace(/[\s-]/g, ""),
        country: geo.country,
        city: geo.city,
        address: address.trim(),
      });
      setProfile(updated);
      setStatus({ kind: "ok", text: "اتحفظت بياناتك." });
    } catch (err) {
      const fields = arabicFieldErrors(describeApiError(err).fields);
      setErrors(fields);
      setStatus({ kind: "err", text: Object.keys(fields).length ? "راجع البيانات المعلّمة بالأحمر." : "مقدرناش نحفظ، جرّب تاني." });
    } finally {
      setSaving(false);
    }
  };

  const linkGoogle = async () => {
    if (!profile.email_verified) {
      setLinkHint("أكد إيميلك الأول من الرسالة اللي فوق، وبعدها اربط جوجل.");
      return;
    }
    const { signIn } = await import("next-auth/react");
    await signIn("google", { callbackUrl: "/account/welcome?callbackUrl=%2Faccount" });
  };

  return (
    <div className="account">
      {profile.email_verified ? null : (
        <EmailVerifyBanner onVerified={() => setProfile({ ...profile, email_verified: true })} />
      )}
      <div className="account-grid">
        <form className="panel" onSubmit={save} noValidate>
          <h2 className="panel-h">بيانات الحساب</h2>
          <p className="note">
            الإيميل: <b dir="ltr">{profile.email}</b>{" "}
            {profile.email_verified ? <span className="flag flag--ok">متأكد</span> : <span className="flag">مش متأكد</span>}
          </p>
          <div className="field-row">
            <Field label="الاسم الأول" error={errors.first_name}>
              {(props) => <input {...props} autoComplete="given-name" value={firstName} onChange={(e) => setFirstName(e.target.value)} />}
            </Field>
            <Field label="اسم العائلة" error={errors.last_name}>
              {(props) => <input {...props} autoComplete="family-name" value={lastName} onChange={(e) => setLastName(e.target.value)} />}
            </Field>
          </div>
          <GeoFields countries={countries} value={geo} onChange={setGeo} errors={errors} />
          <Field label="العنوان" error={errors.address}>
            {(props) => <textarea {...props} rows={3} value={address} onChange={(e) => setAddress(e.target.value)} />}
          </Field>
          {status ? (
            <p className={status.kind === "ok" ? "form-ok" : "form-err"} role="status">
              {status.text}
            </p>
          ) : null}
          <button type="submit" className="btn btn--green" disabled={saving}>
            {saving ? "بنحفظ…" : "احفظ التعديلات"}
          </button>
        </form>
        <aside className="panel account-side">
          <h2 className="panel-h">حسابي</h2>
          <Link className="account-link" href="/account/orders">
            طلباتي
          </Link>
          <a className="account-link" href="/wishlist">
            المفضلة
          </a>
          {googleEnabled ? (
            <>
              <button type="button" className="account-link" onClick={() => void linkGoogle()}>
                اربط حساب جوجل
              </button>
              {linkHint ? <p className="note">{linkHint}</p> : null}
            </>
          ) : null}
          <button type="button" className="account-link account-link--out" onClick={() => void signOutStore()}>
            خروج
          </button>
        </aside>
      </div>
    </div>
  );
}
