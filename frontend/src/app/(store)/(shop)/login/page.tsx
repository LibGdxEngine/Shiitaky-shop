import type { Metadata } from "next";
import { safeCallback } from "@/features/shiitakee/account/callback";
import { AuthPanel, googleConfigured } from "@/features/shiitakee/auth/AuthPanel";
import { LoginForm } from "@/features/shiitakee/auth/LoginForm";
import { firstParam } from "@/features/shiitakee/format";
import { storefrontApi } from "@/lib/api/storefront";

export const metadata: Metadata = { title: "تسجيل الدخول", robots: { index: false } };

type RawSearch = Record<string, string | string[] | undefined>;

/** The single Shitake-Shop sign-in (NextAuth `pages.signIn`). */
export default async function LoginPage({ searchParams }: { searchParams: Promise<RawSearch> }) {
  const raw = await searchParams;
  const callbackUrl = safeCallback(firstParam(raw.callbackUrl));
  const providers = await storefrontApi.socialProviders();
  return (
    <AuthPanel
      title="تسجيل الدخول"
      lead="أهلاً بيك تاني. ادخل بإيميلك وكلمة السر."
      footer={
        <>
          معندكش حساب؟{" "}
          <a className="inline-link" href={`/signup${callbackUrl !== "/" ? `?callbackUrl=${encodeURIComponent(callbackUrl)}` : ""}`}>
            أنشئ حساب
          </a>
        </>
      }
    >
      <LoginForm
        googleEnabled={googleConfigured(providers)}
        callbackUrl={callbackUrl}
        error={firstParam(raw.error) || undefined}
        ticket={firstParam(raw.ticket) || undefined}
      />
    </AuthPanel>
  );
}
