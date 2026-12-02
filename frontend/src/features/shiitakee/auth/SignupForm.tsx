"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { signIn } from "next-auth/react";
import { describeApiError } from "@/lib/api/errors";
import { storeAccountApi } from "@/lib/api/store";
import { afterSignIn } from "../account/session";
import { arabicFieldErrors, Field, GeoFields, mobileError, type Country, type GeoValue } from "../forms/fields";
import { GoogleButton } from "./GoogleButton";
import { welcomeHref } from "./LoginForm";

type Errors = Partial<Record<"first_name" | "last_name" | "email" | "password" | "address" | keyof GeoValue, string>>;

/** 0–3: length ≥ 8, a letter and a digit (the server rule), plus a bonus for length ≥ 12 or a symbol. */
export function passwordStrength(password: string): { score: number; label: string } {
  const rule = password.length >= 8 && /\p{L}/u.test(password) && /\d/.test(password);
  if (!password) return { score: 0, label: "" };
  if (!rule) return { score: 1, label: "ضعيفة: 8 حروف على الأقل وفيها حرف ورقم" };
  if (password.length >= 12 || /[^\p{L}\d]/u.test(password)) return { score: 3, label: "قوية" };
  return { score: 2, label: "كويسة" };
}

/**
 * Sign-up with every FC9 field: name, email, password, mobile, country, city (only that
 * country's) and the address as text. Success signs the shopper in at once.
 */
export function SignupForm({
  countries,
  googleEnabled,
  callbackUrl,
}: {
  countries: Country[];
  googleEnabled: boolean;
  callbackUrl: string;
}) {
  const router = useRouter();
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [geo, setGeo] = useState<GeoValue>({
    country: countries.some((c) => c.iso2 === "EG") ? "EG" : countries[0]?.iso2 ?? "",
    city: "",
    mobile: "",
  });
  const [address, setAddress] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState("");
  const [loading, setLoading] = useState(false);
  const strength = passwordStrength(password);

  const validate = (): Errors => {
    const next: Errors = {};
    if (!firstName.trim()) next.first_name = "اكتب الاسم الأول";
    if (!lastName.trim()) next.last_name = "اكتب اسم العائلة";
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) next.email = "اكتب إيميل صحيح";
    if (strength.score < 2) next.password = "كلمة السر لازم تكون 8 حروف على الأقل وفيها حرف ورقم";
    const mobile = mobileError(geo.mobile, countries.find((c) => c.iso2 === geo.country));
    if (mobile) next.mobile = mobile;
    if (!geo.country) next.country = "اختار الدولة";
    if (!geo.city) next.city = "اختار المدينة";
    if (address.trim().length < 5) next.address = "اكتب العنوان بالتفصيل";
    return next;
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found = validate();
    setErrors(found);
    setFormError("");
    if (Object.keys(found).length) return;
    setLoading(true);
    try {
      await storeAccountApi.register({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        email: email.trim(),
        password,
        mobile: geo.mobile.replace(/[\s-]/g, ""),
        country: geo.country,
        city: geo.city,
        address: address.trim(),
      });
    } catch (error) {
      setLoading(false);
      const failure = describeApiError(error);
      const fields = arabicFieldErrors(failure.fields);
      setErrors(fields as Errors);
      setFormError(
        failure.status === 429
          ? "محاولات كتير، استنى شوية وجرّب تاني."
          : failure.code === "account_unavailable"
            ? failure.message
            : Object.keys(fields).length
              ? "راجع البيانات المعلّمة بالأحمر."
              : "مقدرناش ننشئ الحساب دلوقتي، جرّب تاني.",
      );
      return;
    }
    const result = await signIn("store-credentials", { redirect: false, email: email.trim(), password });
    if (!result?.ok || result.error) {
      router.push("/login");
      return;
    }
    await afterSignIn();
    router.push(welcomeHref(callbackUrl));
  };

  return (
    <>
      <form className="auth-form" onSubmit={submit} noValidate>
        <div className="field-row">
          <Field label="الاسم الأول" error={errors.first_name}>
            {(props) => <input {...props} autoComplete="given-name" value={firstName} onChange={(e) => setFirstName(e.target.value)} />}
          </Field>
          <Field label="اسم العائلة" error={errors.last_name}>
            {(props) => <input {...props} autoComplete="family-name" value={lastName} onChange={(e) => setLastName(e.target.value)} />}
          </Field>
        </div>
        <Field label="الإيميل" error={errors.email}>
          {(props) => (
            <input {...props} type="email" autoComplete="email" inputMode="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} />
          )}
        </Field>
        <Field label="كلمة السر" error={errors.password} hint={strength.label || "8 حروف على الأقل وفيها حرف ورقم"}>
          {(props) => (
            <>
              <input {...props} type="password" autoComplete="new-password" dir="ltr" value={password} onChange={(e) => setPassword(e.target.value)} />
              <span className={`meter meter--${strength.score}`} aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
            </>
          )}
        </Field>
        <GeoFields countries={countries} value={geo} onChange={setGeo} errors={errors} />
        <Field label="العنوان" error={errors.address} hint="الشارع، رقم العمارة والشقة، وعلامة مميزة">
          {(props) => <textarea {...props} rows={3} autoComplete="street-address" value={address} onChange={(e) => setAddress(e.target.value)} />}
        </Field>
        {formError ? (
          <p className="form-err" role="alert">
            {formError}
          </p>
        ) : null}
        <button type="submit" className="btn btn--green btn--block" disabled={loading}>
          {loading ? "بننشئ حسابك…" : "إنشاء الحساب"}
        </button>
      </form>
      {googleEnabled ? (
        <>
          <div className="or">
            <span>أو</span>
          </div>
          <GoogleButton callbackUrl={welcomeHref(callbackUrl)} label="التسجيل بجوجل" />
        </>
      ) : null}
    </>
  );
}
