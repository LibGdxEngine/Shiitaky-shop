import type { Metadata } from "next";
import { SuccessView } from "@/features/shiitakee/checkout/SuccessView";
import { firstParam } from "@/features/shiitakee/format";
import { storefrontApi } from "@/lib/api/storefront";

export const metadata: Metadata = { title: "تم تسجيل الطلب", robots: { index: false } };

export default async function CheckoutSuccessPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const raw = (await searchParams).ref;
  const reference = firstParam(raw).slice(0, 40);
  const settings = await storefrontApi.settings();
  return (
    <div className="wrap sec sec--page">
      <SuccessView reference={reference} whatsapp={settings.whatsapp_number ?? ""} />
    </div>
  );
}
