import type { Metadata } from "next";
import { CartView } from "@/features/shiitakee/cart/CartView";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { storefrontApi } from "@/lib/api/storefront";

export const metadata: Metadata = { title: "السلة", robots: { index: false } };

/** Cities come as props (cached, tag `geo`) for the shipping estimator. */
export default async function CartPage() {
  const countries = await storefrontApi.countries();
  return (
    <>
      <PageHead title="سلة المشتريات" lead="اختار مدينتك وشوف إجمالي طلبك بالشحن قبل ما تأكد." />
      <div className="wrap sec sec--page">
        <CartView countries={countries} />
      </div>
    </>
  );
}
