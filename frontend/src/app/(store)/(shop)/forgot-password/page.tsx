import type { Metadata } from "next";
import { AuthPanel } from "@/features/shiitakee/auth/AuthPanel";
import { ForgotPasswordForm } from "@/features/shiitakee/auth/ForgotPasswordForm";

export const metadata: Metadata = { title: "نسيت كلمة السر", robots: { index: false } };

export default function ForgotPasswordPage() {
  return (
    <AuthPanel
      title="نسيت كلمة السر"
      lead="هنبعتلك كود على إيميلك تغيّر بيه كلمة السر."
      footer={
        <>
          افتكرتها؟{" "}
          <a className="inline-link" href="/login">
            ارجع للدخول
          </a>
        </>
      }
    >
      <ForgotPasswordForm />
    </AuthPanel>
  );
}
