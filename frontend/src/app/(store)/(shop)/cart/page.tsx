import type { Metadata } from "next";
import { CartView } from "@/features/shiitakee/cart/CartView";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";

export const metadata: Metadata = { title: "السلة", robots: { index: false } };

export default function CartPage() {
  return (
    <>
      <PageHead title="سلة المشتريات" lead="الأسعار بتتحدّث من المتجر قبل ما تأكد الطلب." />
      <div className="wrap sec sec--page">
        <CartView />
      </div>
    </>
  );
}
