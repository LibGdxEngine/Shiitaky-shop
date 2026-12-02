import type { Metadata } from "next";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { CheckoutForm } from "@/features/shiitakee/checkout/CheckoutForm";
import { storefrontApi } from "@/lib/api/storefront";

export const metadata: Metadata = { title: "إتمام الطلب", robots: { index: false } };

/** Countries and cities come as props (cached, tag `geo`), so the form makes no request for them. */
export default async function CheckoutPage() {
  const countries = await storefrontApi.countries();
  return (
    <>
      <PageHead title="إتمام الطلب" lead="املا بيانات التوصيل، وهنفتح واتساب بتفاصيل طلبك." />
      <div className="wrap sec sec--page">
        <CheckoutForm countries={countries} />
      </div>
    </>
  );
}
