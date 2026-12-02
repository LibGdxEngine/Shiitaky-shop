import type { Metadata } from "next";
import { AccountView } from "@/features/shiitakee/account/AccountView";
import { requireSession } from "@/features/shiitakee/account/guard";
import { googleConfigured } from "@/features/shiitakee/auth/AuthPanel";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { storefrontApi } from "@/lib/api/storefront";

export const metadata: Metadata = { title: "حسابي", robots: { index: false } };

export default async function AccountPage() {
  await requireSession("/account");
  const [countries, providers] = await Promise.all([storefrontApi.countries(), storefrontApi.socialProviders()]);
  return (
    <>
      <PageHead title="حسابي" lead="بيانات التوصيل اللي بنملاها لك في كل طلب." />
      <div className="wrap sec sec--page">
        <AccountView countries={countries} googleEnabled={googleConfigured(providers)} />
      </div>
    </>
  );
}
