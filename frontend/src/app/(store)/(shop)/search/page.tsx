import type { Metadata } from "next";
import { headers } from "next/headers";
import type { components } from "@/lib/api/generated";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { Pager } from "@/features/shiitakee/catalog/Pager";
import { ProductGrid } from "@/features/shiitakee/catalog/ProductGrid";
import { categoryHref, firstParam, fmt } from "@/features/shiitakee/format";
import { storeServerApi } from "@/lib/api/store-server";
import { storefrontApi } from "@/lib/api/storefront";
import { clientIpFrom } from "@/lib/client-ip";

export const metadata: Metadata = { title: "البحث", robots: { index: false } };

const PAGE_SIZE = 48;
type Page = components["schemas"]["PaginatedProductCardList"];

/** Full search results. Works without JS: the navbar search box is a GET form to this page. */
export default async function SearchPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const raw = await searchParams;
  const q = firstParam(raw.q).trim().slice(0, 100);
  const page = Math.max(1, Number.parseInt(firstParam(raw.page), 10) || 1);
  let result: Page = { count: 0, results: [] };
  let failed = false;
  if (q.length >= 2) {
    const ip = clientIpFrom((await headers()).get("x-forwarded-for"));
    try {
      result = await storeServerApi.search({ q, page, page_size: PAGE_SIZE }, ip);
    } catch {
      failed = true;
    }
  }
  const suggestions = result.count
    ? []
    : (await storefrontApi.categories().catch(() => [])).filter((c) => c.show_on_home).slice(0, 8);
  const href = (p: number) => `/search?q=${encodeURIComponent(q)}${p > 1 ? `&page=${p}` : ""}`;

  return (
    <>
      <PageHead
        title={q ? `نتائج البحث عن «${q}»` : "البحث"}
        lead={q.length >= 2 && !failed ? `${fmt(result.count)} نتيجة` : undefined}
      />
      <div className="wrap sec sec--page">
        <form className="filters" action="/search" method="get" role="search">
          <label className="grow">
            <span className="sr-only">كلمة البحث</span>
            <input type="search" name="q" defaultValue={q} placeholder="اكتب اسم المنتج…" minLength={2} />
          </label>
          <button type="submit" className="btn btn--green btn--sm">
            ابحث
          </button>
        </form>
        {failed ? <p className="form-err">البحث مش متاح دلوقتي، جرّب تاني بعد شوية.</p> : null}
        {result.results.length ? (
          <>
            <ProductGrid products={result.results} />
            <Pager page={page} total={result.count} pageSize={PAGE_SIZE} href={href} />
          </>
        ) : q.length >= 2 && !failed ? (
          <div className="empty panel">
            <p>لا توجد نتائج لـ «{q}». جرّب كلمة تانية، أو تصفّح الأقسام:</p>
            <div className="chips">
              {suggestions.map((c) => (
                <a key={c.id} className="chip" href={categoryHref(c.slug)}>
                  {c.name}
                </a>
              ))}
            </div>
          </div>
        ) : q.length < 2 ? (
          <p className="note">اكتب حرفين على الأقل عشان نبدأ البحث.</p>
        ) : null}
      </div>
    </>
  );
}
