import type { MetadataRoute } from "next";
import { blogHref, categoryHref, productHref } from "@/features/shiitakee/format";
import { POLICIES } from "@/features/shiitakee/policy/policies";
import { absoluteUrl } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

export const revalidate = 3600;

/**
 * Every active product, category and published post; the slug lists are cached (tag `catalog`/`blog`).
 * Product and post entries carry their main image, so Google Images can index them.
 */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const [slugs, posts] = await Promise.all([
    storefrontApi.productSlugs().catch(() => ({ products: [], categories: [] })),
    storefrontApi.posts().catch(() => ({ count: 0, results: [] })),
  ]);
  return [
    { url: absoluteUrl("/"), changeFrequency: "daily", priority: 1 },
    { url: absoluteUrl("/shop"), changeFrequency: "daily", priority: 0.8 },
    { url: absoluteUrl("/blog"), changeFrequency: "weekly", priority: 0.6 },
    ...POLICIES.map((p) => ({ url: absoluteUrl(p.href), changeFrequency: "yearly" as const, priority: 0.3 })),
    ...slugs.categories.map((c) => ({ url: absoluteUrl(categoryHref(c.slug ?? "")), lastModified: c.updated_at, priority: 0.7 })),
    ...slugs.products.map((p) => ({
      url: absoluteUrl(productHref(p.slug ?? "")),
      lastModified: p.updated_at,
      priority: 0.9,
      ...(p.image ? { images: [absoluteUrl(p.image)] } : {}),
    })),
    ...posts.results.map((post) => {
      const cover = post.cover ? post.cover.renditions["1024"] ?? post.cover.src : null;
      return {
        url: absoluteUrl(blogHref(post.slug ?? "")),
        lastModified: post.published_at ?? undefined,
        priority: 0.5,
        ...(cover ? { images: [absoluteUrl(cover)] } : {}),
      };
    }),
  ];
}
