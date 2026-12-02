import type { Metadata } from "next";
import { requireSession } from "@/features/shiitakee/account/guard";
import { OrdersView } from "@/features/shiitakee/account/OrdersView";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";

export const metadata: Metadata = { title: "طلباتي", robots: { index: false } };

export default async function OrdersPage() {
  await requireSession("/account/orders");
  return (
    <>
      <PageHead title="طلباتي" crumbs={[{ href: "/account", label: "حسابي" }]} />
      <div className="wrap sec sec--page">
        <OrdersView />
      </div>
    </>
  );
}
