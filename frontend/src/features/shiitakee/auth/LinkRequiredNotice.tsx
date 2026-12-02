"use client";

import { useState } from "react";
import { signIn } from "next-auth/react";
import { socialLinkApi } from "@/lib/api/store";
import { Field } from "../forms/fields";

type Step = "notice" | "code" | "done";

/**
 * Shown on /login after Google was refused for an existing, unverified password account (A2/A7).
 * The visitor can sign in with the password, reset it, or prove the address with an email code
 * and then either link Google to the account ("ده حسابي") or reclaim it ("ماعملتش الحساب ده").
 */
export function LinkRequiredNotice({ ticket, callbackUrl }: { ticket: string; callbackUrl: string }) {
  const [step, setStep] = useState<Step>("notice");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"link" | "reclaim" | null>(null);

  const requestCode = async () => {
    setBusy(true);
    setError("");
    try {
      await socialLinkApi.request(ticket);
      setStep("code");
    } catch {
      setError("مقدرناش نبعت الكود. لو عدّت ربع ساعة، ادخل بجوجل تاني وجرّب.");
    } finally {
      setBusy(false);
    }
  };

  const confirm = async (chosen: "link" | "reclaim") => {
    if (!/^\d{4,8}$/.test(code.trim())) {
      setError("اكتب الكود اللي وصلك على الإيميل");
      return;
    }
    setBusy(true);
    setError("");
    setMode(chosen);
    try {
      await socialLinkApi.confirm({ ticket, code: code.trim(), mode: chosen });
      setStep("done");
      await signIn("google", { callbackUrl: `/account/welcome?callbackUrl=${encodeURIComponent(callbackUrl)}` });
    } catch {
      setBusy(false);
      setError("الكود غير صحيح أو انتهت صلاحيته.");
    }
  };

  return (
    <div className="notice notice--warn" role="alert">
      <p>
        <b>الإيميل ده مسجل عندنا بباسورد.</b> ادخل بالباسورد أو استرجعه بالإيميل، وبعدها تقدر تربط جوجل.
      </p>
      {step === "notice" ? (
        <div className="notice-actions">
          <a className="inline-link" href="#login-form">
            الدخول بكلمة السر
          </a>
          <a className="inline-link" href="/forgot-password">
            نسيت كلمة السر
          </a>
          {ticket ? (
            <button type="button" className="btn btn--outline btn--sm" onClick={requestCode} disabled={busy}>
              {busy ? "بنبعت…" : "ابعتلي كود على الإيميل"}
            </button>
          ) : null}
        </div>
      ) : null}
      {step === "code" ? (
        <div className="notice-code">
          <p className="note">لو الإيميل ده بتاعك، هيوصلك كود. اكتبه هنا واختار:</p>
          <Field label="الكود">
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
          <div className="notice-actions">
            <button type="button" className="btn btn--green btn--sm" disabled={busy} onClick={() => confirm("link")}>
              {busy && mode === "link" ? "بنربط…" : "ده حسابي، اربط جوجل"}
            </button>
            <button type="button" className="btn btn--outline btn--sm" disabled={busy} onClick={() => confirm("reclaim")}>
              {busy && mode === "reclaim" ? "بنسترجع…" : "ماعملتش الحساب ده، استرجعه"}
            </button>
          </div>
          <p className="note">«استرجاع» بيلغي كلمة السر القديمة وبيمسح بيانات التوصيل اللي على الحساب.</p>
        </div>
      ) : null}
      {step === "done" ? <p className="note">تمام، بنكمّل الدخول بجوجل…</p> : null}
      {error ? <p className="form-err">{error}</p> : null}
    </div>
  );
}
