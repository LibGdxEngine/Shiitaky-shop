import type { Metadata } from "next";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { WishlistView } from "@/features/shiitakee/wishlist/WishlistView";

export const metadata: Metadata = { title: "المفضلة", robots: { index: false } };

export default function WishlistPage() {
  const site = (process.env.SITE_URL || "http://localhost").replace(/\/+$/, "");
  return (
    <>
      <PageHead title="المفضلة" lead="المنتجات اللي حفظتها، بأسعارها الحالية." />
      <div className="wrap sec sec--page">
        <WishlistView siteUrl={site} />
      </div>
    </>
  );
}
