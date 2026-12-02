import type { Metadata } from "next";
import { requireSession } from "@/features/shiitakee/account/guard";
import { OrderDetailView } from "@/features/shiitakee/account/OrdersView";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { decodeSlug } from "@/features/shiitakee/format";

export const metadata: Metadata = { title: "تفاصيل الطلب", robots: { index: false } };

export default async function OrderPage({ params }: { params: Promise<{ reference: string }> }) {
  const reference = decodeSlug((await params).reference);
  await requireSession(`/account/orders/${encodeURIComponent(reference)}`);
  return (
    <>
      <PageHead
        title="تفاصيل الطلب"
        crumbs={[
          { href: "/account", label: "حسابي" },
          { href: "/account/orders", label: "طلباتي" },
        ]}
      />
      <div className="wrap sec sec--page">
        <OrderDetailView reference={reference} />
      </div>
    </>
  );
}
