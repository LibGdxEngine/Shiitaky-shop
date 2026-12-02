import type { Metadata } from "next";
import { safeCallback } from "@/features/shiitakee/account/callback";
import { firstParam } from "@/features/shiitakee/format";
import { AuthPanel, googleConfigured } from "@/features/shiitakee/auth/AuthPanel";
import { SignupForm } from "@/features/shiitakee/auth/SignupForm";
import { storefrontApi } from "@/lib/api/storefront";

export const metadata: Metadata = { title: "إنشاء حساب", robots: { index: false } };

type RawSearch = Record<string, string | string[] | undefined>;

export default async function SignupPage({ searchParams }: { searchParams: Promise<RawSearch> }) {
  const raw = (await searchParams).callbackUrl;
  const callbackUrl = safeCallback(firstParam(raw));
  const [countries, providers] = await Promise.all([storefrontApi.countries(), storefrontApi.socialProviders()]);
  return (
    <AuthPanel
      title="إنشاء حساب"
      lead="سجّل مرة واحدة، ونملالك بيانات التوصيل في كل طلب."
      footer={
        <>
          عندك حساب؟{" "}
          <a className="inline-link" href="/login">
            ادخل
          </a>
        </>
      }
    >
      <SignupForm countries={countries} googleEnabled={googleConfigured(providers)} callbackUrl={callbackUrl} />
    </AuthPanel>
  );
}
