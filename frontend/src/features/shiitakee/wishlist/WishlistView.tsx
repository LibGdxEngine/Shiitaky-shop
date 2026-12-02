"use client";

import { useEffect, useState } from "react";
import { storeApi } from "@/lib/api/store";
import { cartProduct, productHref } from "../format";
import { cart } from "../cart/cart-store";
import type { ProductCardData } from "../types";
import { ProductCard } from "../ui/ProductCard";
import { WhatsAppIcon } from "../ui/icons";
import { toggleWishlist, useWishlistIds, wishlist } from "./wishlist-store";

/**
 * The saved products with live prices and stock (`products/?ids=`). Ids the API no longer returns
 * (deleted or hidden products) are dropped from storage silently.
 */
export function WishlistView({ siteUrl }: { siteUrl: string }) {
  const ids = useWishlistIds();
  const key = [...ids].sort().join(",");
  const [loaded, setLoaded] = useState<{ key: string; products: ProductCardData[] | null; failed: boolean }>({
    key: "",
    products: null,
    failed: false,
  });
  /* While a new id set loads, the previous products stay on screen (filtered by `ids` below). */
  const products = !key ? [] : loaded.products;
  const failed = Boolean(key) && loaded.key === key && loaded.failed;

  useEffect(() => {
    if (!key) return;
    let live = true;
    storeApi
      .listProducts({ ids: key, page_size: 100 })
      .then((page) => {
        if (!live) return;
        setLoaded({ key, products: page.results, failed: false });
        const found = new Set(page.results.map((p) => p.id));
        const current = wishlist.ids();
        if (current.some((id) => !found.has(id)) && key.split(",").every((id) => current.includes(id))) {
          wishlist.replace(current.filter((id) => found.has(id)));
        }
      })
      .catch(() => {
        if (live) setLoaded((previous) => ({ ...previous, key, failed: true }));
      });
    return () => {
      live = false;
    };
  }, [key]);

  const shown = (products ?? []).filter((p) => ids.includes(p.id));

  if (products === null && !failed) return <p className="note" role="status">بنحمّل المفضلة…</p>;
  if (failed) return <p className="form-err">مقدرناش نحمّل المفضلة، جرّب تاني.</p>;
  if (!shown.length) {
    return (
      <div className="empty panel">
        <p>لسه مفيش منتجات في المفضلة. دوس على القلب في أي منتج عشان تحفظه هنا.</p>
        <a className="btn btn--green" href="/shop">
          تسوّق المنتجات
        </a>
      </div>
    );
  }

  const available = shown.filter((p) => p.in_stock !== false);
  const shareText = shown.map((p) => `${p.name}\n${siteUrl}${productHref(p.slug)}`).join("\n\n");

  return (
    <>
      <div className="panel-actions panel-actions--top">
        <button
          type="button"
          className="btn btn--green btn--sm"
          disabled={!available.length}
          onClick={() => available.forEach((p) => cart.add(cartProduct(p)))}
        >
          أضف الكل للسلة ({available.length})
        </button>
        <a className="more lnk" href={`https://wa.me/?text=${encodeURIComponent(`المفضلة من شيتاكي:\n\n${shareText}`)}`}>
          <WhatsAppIcon size={18} />
          <span>شارك المفضلة</span>
        </a>
      </div>
      <div className="grid">
        {shown.map((p) => (
          <div key={p.id} className="wl-item">
            <ProductCard product={p} />
            <div className="wl-actions">
              <button
                type="button"
                className="more lnk"
                disabled={p.in_stock === false}
                onClick={() => {
                  cart.add(cartProduct(p));
                  toggleWishlist(p.id);
                }}
              >
                انقل للسلة
              </button>
              <button type="button" className="more lnk more--muted" onClick={() => toggleWishlist(p.id)}>
                احذف
              </button>
            </div>
          </div>
        ))}
      </div>
    </>
  );
}
