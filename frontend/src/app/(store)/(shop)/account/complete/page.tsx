import type { Metadata } from "next";
import { safeCallback } from "@/features/shiitakee/account/callback";
import { firstParam } from "@/features/shiitakee/format";
import { requireSession } from "@/features/shiitakee/account/guard";
import { CompleteProfileForm } from "@/features/shiitakee/account/WelcomeView";
import { AuthPanel } from "@/features/shiitakee/auth/AuthPanel";
import { storefrontApi } from "@/lib/api/storefront";

export const metadata: Metadata = { title: "كمّل بياناتك", robots: { index: false } };

export default async function CompleteProfilePage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const raw = (await searchParams).callbackUrl;
  const callbackUrl = safeCallback(firstParam(raw));
  await requireSession(`/account/complete?callbackUrl=${encodeURIComponent(callbackUrl)}`);
  const countries = await storefrontApi.countries();
  return (
    <AuthPanel title="كمّل بياناتك" lead="رقم الموبايل والعنوان عشان نوصّلك طلباتك من غير ما تكتبهم كل مرة.">
      <CompleteProfileForm countries={countries} callbackUrl={callbackUrl} />
    </AuthPanel>
  );
}
