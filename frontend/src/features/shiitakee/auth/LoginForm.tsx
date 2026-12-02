"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { signIn } from "next-auth/react";
import { afterSignIn } from "../account/session";
import { Field } from "../forms/fields";
import { GoogleButton } from "./GoogleButton";
import { LinkRequiredNotice } from "./LinkRequiredNotice";

const ERRORS: Record<string, string> = {
  INVALID_CREDENTIALS: "الإيميل أو كلمة السر غير صحيحة.",
  THROTTLED: "محاولات كتير في وقت قصير. استنى شوية وجرّب تاني.",
  UNAVAILABLE: "الدخول مش متاح دلوقتي، جرّب تاني بعد شوية.",
};

/** Where a successful sign-in goes: the welcome step, which finishes incomplete profiles. */
export const welcomeHref = (callbackUrl: string) => `/account/welcome?callbackUrl=${encodeURIComponent(callbackUrl)}`;

/**
 * The single Shitake-Shop sign-in: email + password through the `store-credentials` provider,
 * plus Google when it is configured. `?error=LINK_REQUIRES_PASSWORD&ticket=…` (a Google sign-in
 * refused for an unverified password account) shows the link/reclaim notice instead.
 */
export function LoginForm({
  googleEnabled,
  callbackUrl,
  error,
  ticket,
}: {
  googleEnabled: boolean;
  callbackUrl: string;
  error?: string;
  ticket?: string;
}) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [formError, setFormError] = useState(
    error && error !== "LINK_REQUIRES_PASSWORD" ? "مقدرناش نكمّل الدخول. جرّب تاني." : "",
  );
  const [loading, setLoading] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found: typeof errors = {};
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) found.email = "اكتب إيميل صحيح";
    if (!password) found.password = "اكتب كلمة السر";
    setErrors(found);
    setFormError("");
    if (Object.keys(found).length) return;
    setLoading(true);
    const result = await signIn("store-credentials", { redirect: false, email: email.trim(), password });
    if (!result?.ok || result.error) {
      setLoading(false);
      setFormError(ERRORS[result?.error ?? ""] ?? ERRORS.UNAVAILABLE);
      return;
    }
    await afterSignIn();
    router.push(welcomeHref(callbackUrl));
  };

  return (
    <>
      {error === "LINK_REQUIRES_PASSWORD" ? <LinkRequiredNotice ticket={ticket ?? ""} callbackUrl={callbackUrl} /> : null}
      <form className="auth-form" onSubmit={submit} noValidate id="login-form">
        <Field label="الإيميل" error={errors.email}>
          {(props) => (
            <input
              {...props}
              type="email"
              autoComplete="email"
              inputMode="email"
              dir="ltr"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          )}
        </Field>
        <Field label="كلمة السر" error={errors.password}>
          {(props) => (
            <input
              {...props}
              type="password"
              autoComplete="current-password"
              dir="ltr"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          )}
        </Field>
        <a className="inline-link auth-forgot" href="/forgot-password">
          نسيت كلمة السر؟
        </a>
        {formError ? (
          <p className="form-err" role="alert">
            {formError}
          </p>
        ) : null}
        <button type="submit" className="btn btn--green btn--block" disabled={loading}>
          {loading ? "بندخّلك…" : "دخول"}
        </button>
      </form>
      {googleEnabled ? (
        <>
          <div className="or">
            <span>أو</span>
          </div>
          <GoogleButton callbackUrl={welcomeHref(callbackUrl)} />
        </>
      ) : null}
    </>
  );
}
