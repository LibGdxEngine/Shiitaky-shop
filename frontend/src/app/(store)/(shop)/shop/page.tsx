import type { Metadata } from "next";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { Pager } from "@/features/shiitakee/catalog/Pager";
import { ProductGrid } from "@/features/shiitakee/catalog/ProductGrid";
import { categoryHref, firstParam, fmt } from "@/features/shiitakee/format";
import { pageMetadata } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

const PAGE_SIZE = 24;
const SORTS: Record<string, string> = {
  "": "الأكثر مبيعاً",
  newest: "الأحدث",
  price: "السعر: من الأقل",
  "-price": "السعر: من الأعلى",
  "-rating": "الأعلى تقييماً",
  name: "الاسم",
};

type RawSearch = Record<string, string | string[] | undefined>;

/**
 * Sort, "offers only" and campaign (utm_*) parameters make deeplinks, not new pages: the canonical
 * keeps only the page number, and a category filter points at that category's own page.
 */
export async function generateMetadata({ searchParams }: { searchParams: Promise<RawSearch> }): Promise<Metadata> {
  const raw = await searchParams;
  const category = firstParam(raw.category);
  const page = Math.max(1, Number.parseInt(firstParam(raw.page), 10) || 1);
  const path = category ? categoryHref(category) : page > 1 ? `/shop?page=${page}` : "/shop";
  return pageMetadata({
    title: page > 1 ? `المتجر — صفحة ${fmt(page)}` : "المتجر",
    description: "كل منتجات شيتاكي: عسل، أعشاب، مكملات، ماتشا، زيوت ومكسرات. الدفع عند الاستلام.",
    path,
  });
}

/** All products with category, sort and "offers only" filters (a plain GET form, no JS needed). */
export default async function ShopPage({ searchParams }: { searchParams: Promise<RawSearch> }) {
  const raw = await searchParams;
  const category = firstParam(raw.category);
  const sale = firstParam(raw.sale) === "1";
  const sortParam = firstParam(raw.sort);
  const sort = sortParam in SORTS ? sortParam : "";
  const page = Math.max(1, Number.parseInt(firstParam(raw.page), 10) || 1);
  const [categories, result] = await Promise.all([
    storefrontApi.categories().catch(() => []),
    storefrontApi
      .products({
        category: category || undefined,
        ordering: sort || undefined,
        on_sale: sale ? "true" : undefined,
        page,
        page_size: PAGE_SIZE,
      })
      .catch(() => ({ count: 0, results: [] })),
  ]);
  const href = (p: number) => {
    const params = new URLSearchParams();
    if (category) params.set("category", category);
    if (sort) params.set("sort", sort);
    if (sale) params.set("sale", "1");
    if (p > 1) params.set("page", String(p));
    const qs = params.toString();
    return `/shop${qs ? `?${qs}` : ""}`;
  };

  return (
    <>
      <PageHead title="المتجر" lead={`${fmt(result.count)} منتج طبيعي، والدفع عند الاستلام.`} />
      <div className="wrap sec sec--page">
        <form className="filters" action="/shop" method="get">
          <label>
            <span>القسم</span>
            <select name="category" defaultValue={category}>
              <option value="">كل الأقسام</option>
              {categories
                .filter((c) => c.product_count > 0)
                .map((c) => (
                  <option key={c.id} value={c.slug}>
                    {c.name} ({fmt(c.product_count)})
                  </option>
                ))}
            </select>
          </label>
          <label>
            <span>الترتيب</span>
            <select name="sort" defaultValue={sort}>
              {Object.entries(SORTS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="check">
            <input type="checkbox" name="sale" value="1" defaultChecked={sale} />
            العروض بس
          </label>
          <button type="submit" className="btn btn--green btn--sm">
            طبّق
          </button>
        </form>
        {result.results.length ? (
          <>
            <ProductGrid products={result.results} />
            <Pager page={page} total={result.count} pageSize={PAGE_SIZE} href={href} />
          </>
        ) : (
          <div className="empty panel">
            <p>مفيش منتجات بالفلاتر دي.</p>
            <a className="btn btn--outline" href="/shop">
              امسح الفلاتر
            </a>
          </div>
        )}
      </div>
    </>
  );
}
