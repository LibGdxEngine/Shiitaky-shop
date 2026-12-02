"use client";

import { useState } from "react";
import { storeApi, type ProductListQuery } from "@/lib/api/store";
import type { ProductCardData } from "../types";
import { ProductCard } from "../ui/ProductCard";

/** "Load more" under a server-rendered first page; later pages are fetched in the browser. */
export function LoadMore({ query, total, loaded }: { query: ProductListQuery; total: number; loaded: number }) {
  const [products, setProducts] = useState<ProductCardData[]>([]);
  const [page, setPage] = useState(query.page ?? 1);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const shown = loaded + products.length;

  const more = async () => {
    setLoading(true);
    setFailed(false);
    try {
      const next = await storeApi.listProducts({ ...query, page: page + 1 });
      setProducts((current) => [...current, ...next.results]);
      setPage(page + 1);
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      {products.length ? (
        <div className="grid grid--more">
          {products.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      ) : null}
      <div className="grid-more">
        {shown < total ? (
          <button type="button" className="btn btn--outline" onClick={more} disabled={loading}>
            {loading ? "بنحمّل…" : `اعرض منتجات أكتر (${total - shown})`}
          </button>
        ) : null}
        {failed ? <p className="form-err">مقدرناش نحمّل المزيد، جرّب تاني.</p> : null}
      </div>
    </>
  );
}
