"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { signIn } from "next-auth/react";
import { accountsApi } from "@/lib/api/accounts";
import { describeApiError } from "@/lib/api/errors";
import { afterSignIn } from "../account/session";
import { Field } from "../forms/fields";
import { passwordStrength } from "./SignupForm";

type Step = "email" | "code" | "password";

/**
 * Forgot password in one page: email → code (sent by email, or WhatsApp for verified phones) →
 * new password → signed in. The first step always advances (the API never reveals whether an
 * account exists).
 */
export function ForgotPasswordForm() {
  const router = useRouter();
  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [challengeId, setChallengeId] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [loading, setLoading] = useState(false);

  const run = async (action: () => Promise<void>, fallback: string) => {
    setError("");
    setInfo("");
    setLoading(true);
    try {
      await action();
    } catch (err) {
      const failure = describeApiError(err);
      setError(
        failure.status === 429
          ? "محاولات كتير، استنى شوية وجرّب تاني."
          : /[؀-ۿ]/.test(failure.message)
            ? failure.message
            : fallback,
      );
    } finally {
      setLoading(false);
    }
  };

  if (step === "email") {
    return (
      <form
        className="auth-form"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          if (!/^\S+@\S+\.\S+$/.test(email.trim())) {
            setError("اكتب الإيميل اللي سجلت بيه");
            return;
          }
          void run(async () => {
            const response = await accountsApi.forgotPassword({ identifier: email.trim() });
            setChallengeId(response.challenge_id);
            setStep("code");
          }, "مقدرناش نبعت الكود، جرّب تاني.");
        }}
      >
        <p className="note">اكتب إيميلك، ولو له حساب عندنا هيوصلك كود لتغيير كلمة السر.</p>
        <Field label="الإيميل" error={error || undefined}>
          {(props) => (
            <input {...props} type="email" autoComplete="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} />
          )}
        </Field>
        <button type="submit" className="btn btn--green btn--block" disabled={loading}>
          {loading ? "بنبعت…" : "ابعت الكود"}
        </button>
      </form>
    );
  }

  if (step === "code") {
    return (
      <form
        className="auth-form"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          if (!/^\d{4,8}$/.test(code.trim())) {
            setError("اكتب الكود اللي وصلك");
            return;
          }
          void run(async () => {
            const response = await accountsApi.verifyPasswordReset({ challenge_id: challengeId, code: code.trim() });
            setResetToken(response.reset_token);
            setStep("password");
          }, "الكود غير صحيح أو انتهت صلاحيته.");
        }}
      >
        <p className="note">
          لو <b dir="ltr">{email}</b> له حساب عندنا، بعتنا له كود. اكتبه هنا.
        </p>
        <Field label="الكود" error={error || undefined}>
          {(props) => (
            <input
              {...props}
              inputMode="numeric"
              autoComplete="one-time-code"
              dir="ltr"
              maxLength={8}
              value={code}
              onChange={(e) => setCode(e.target.value)}
            />
          )}
        </Field>
        {info ? <p className="note" role="status">{info}</p> : null}
        <button type="submit" className="btn btn--green btn--block" disabled={loading}>
          {loading ? "بنتأكد…" : "تأكيد الكود"}
        </button>
        <div className="auth-row">
          <button
            type="button"
            className="inline-link"
            disabled={loading}
            onClick={() =>
              void run(async () => {
                const response = await accountsApi.resendPasswordReset({ challenge_id: challengeId });
                setInfo(response.message || "لو الطلب صحيح، هيوصلك كود جديد");
              }, "مقدرناش نعيد الإرسال.")
            }
          >
            ابعت الكود تاني
          </button>
          <button type="button" className="inline-link" onClick={() => setStep("email")}>
            غيّر الإيميل
          </button>
        </div>
      </form>
    );
  }

  const strength = passwordStrength(password);
  return (
    <form
      className="auth-form"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (strength.score < 2) {
          setError("كلمة السر لازم تكون 8 حروف على الأقل وفيها حرف ورقم");
          return;
        }
        void run(async () => {
          await accountsApi.resetPassword({ reset_token: resetToken, new_password: password });
          const result = await signIn("store-credentials", { redirect: false, email: email.trim(), password });
          if (result?.ok && !result.error) {
            await afterSignIn();
            router.push("/account/welcome?callbackUrl=%2Faccount");
          } else {
            router.push("/login");
          }
        }, "مقدرناش نغيّر كلمة السر، ابدأ من الأول.");
      }}
    >
      <Field label="كلمة السر الجديدة" error={error || undefined} hint={strength.label || "8 حروف على الأقل وفيها حرف ورقم"}>
        {(props) => (
          <input {...props} type="password" autoComplete="new-password" dir="ltr" value={password} onChange={(e) => setPassword(e.target.value)} />
        )}
      </Field>
      <button type="submit" className="btn btn--green btn--block" disabled={loading}>
        {loading ? "بنحفظ…" : "احفظ كلمة السر وادخل"}
      </button>
    </form>
  );
}
