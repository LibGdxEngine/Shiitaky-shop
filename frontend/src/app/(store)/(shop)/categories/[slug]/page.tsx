import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { LoadMore } from "@/features/shiitakee/catalog/LoadMore";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { ProductGrid } from "@/features/shiitakee/catalog/ProductGrid";
import { categoryHref, decodeSlug, fmt } from "@/features/shiitakee/format";
import { SITE_NAME, absoluteUrl, breadcrumbLd, jsonLd, pageMetadata } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

export const revalidate = 3600;
export const dynamicParams = true;

const PAGE_SIZE = 24;

export async function generateStaticParams() {
  try {
    const { categories } = await storefrontApi.productSlugs();
    return categories.map((c) => ({ slug: c.slug ?? "" })).filter((c) => c.slug);
  } catch {
    return [];
  }
}

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const slug = decodeSlug((await params).slug);
  const category = await storefrontApi.category(slug);
  if (!category) return { title: "القسم مش موجود" };
  return pageMetadata({
    title: category.seo_title || category.name,
    description: category.seo_description || category.description || `تسوّق ${category.name} من ${SITE_NAME}: منتجات طبيعية والدفع عند الاستلام.`,
    path: categoryHref(slug),
  });
}

export default async function CategoryPage({ params }: Props) {
  const slug = decodeSlug((await params).slug);
  const [category, page] = await Promise.all([
    storefrontApi.category(slug),
    storefrontApi.products({ category: slug, page_size: PAGE_SIZE }),
  ]);
  if (!category) notFound();
  const ld = [
    breadcrumbLd([
      { name: SITE_NAME, path: "/" },
      { name: "المتجر", path: "/shop" },
      { name: category.name, path: categoryHref(slug) },
    ]),
    {
      "@context": "https://schema.org",
      "@type": "CollectionPage",
      name: category.name,
      url: absoluteUrl(categoryHref(slug)),
      description: category.seo_description || category.description || undefined,
    },
  ];
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(ld) }} />
      <PageHead
        title={category.name}
        lead={category.description || `${fmt(page.count)} منتج في القسم ده.`}
        crumbs={[{ href: "/shop", label: "المتجر" }]}
      />
      <div className="wrap sec sec--page">
        {page.results.length ? (
          <>
            <ProductGrid products={page.results} />
            <LoadMore query={{ category: slug, page_size: PAGE_SIZE, page: 1 }} total={page.count} loaded={page.results.length} />
          </>
        ) : (
          <div className="empty panel">
            <p>مفيش منتجات في القسم ده دلوقتي.</p>
            <a className="btn btn--outline" href="/shop">
              كل المنتجات
            </a>
          </div>
        )}
      </div>
    </>
  );
}
