import "server-only";

import type { components } from "./generated";
import { ApiError, type RequestOptions } from "./client";
import { createPublicServerApiClient } from "./server";
import { logServerEvent } from "@/lib/telemetry/logger";

type Schemas = components["schemas"];
type Home = Schemas["Home"];
export type PublicSettings = Schemas["PublicSettings"];
export type Country = Schemas["Country"];
export type ProductDetail = Schemas["ProductDetail"];
export type ProductPage = Schemas["PaginatedProductCardList"];
export type PostPage = Schemas["PaginatedPostCardList"];
export type PostDetail = Schemas["PostDetail"];
export type StoreCategory = Schemas["Category"];
export type ReviewPage = Schemas["PaginatedReviewList"];

export interface CatalogStats {
  products: number;
  offers: number;
}

/** Cache tags Django's revalidation signals send to /api/revalidate. */
export const TAGS = {
  catalog: "catalog",
  blog: "blog",
  geo: "geo",
  product: (slug: string) => `product:${slug}`,
} as const;

/** Seconds before a cached read is refreshed even without a revalidation call. */
const HOME_REVALIDATE = 300;
const DETAIL_REVALIDATE = 3600;

const EMPTY_HOME: Home = {
  hero: [],
  categories: [],
  tabs: [],
  honey: [],
  posts: [],
  settings: { whatsapp_number: "", shipping_note: "" },
};
const EMPTY_PAGE = { count: 0, results: [] };

/**
 * A tagged GET through the Next data cache. The Docker build has no backend, so during
 * `next build` an unreachable backend yields `fallback` (ISR and the post-deploy storefront
 * refresh replace it); at runtime the error propagates and Next keeps serving the last good page.
 */
async function cachedGet<T>(
  endpoint: string,
  next: { revalidate: number; tags: string[] },
  fallback: T,
  query?: RequestOptions["query"],
): Promise<T> {
  try {
    return await createPublicServerApiClient({ purpose: "isr" }).get<T>(endpoint, { auth: false, query, next });
  } catch (error) {
    const unreachable = error instanceof ApiError && (error.status === 0 || error.status >= 500);
    if (unreachable && process.env.NEXT_PHASE === "phase-production-build") {
      logServerEvent("WARN", "storefront.build_fallback");
      return fallback;
    }
    throw error;
  }
}

/** Like `cachedGet`, but a 404 becomes `null` so pages can call `notFound()`. */
async function cachedGetOrNull<T>(endpoint: string, next: { revalidate: number; tags: string[] }): Promise<T | null> {
  try {
    return await cachedGet<T | null>(endpoint, next, null);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

const enc = encodeURIComponent;

export const storefrontApi = {
  home: () =>
    cachedGet<Home>("/product/store/home/", { revalidate: HOME_REVALIDATE, tags: [TAGS.catalog, TAGS.blog] }, EMPTY_HOME),

  /** Catalogue totals for the hero: the list endpoints' `count`, one cached call each. */
  catalogStats: async (): Promise<CatalogStats> => {
    const next = { revalidate: HOME_REVALIDATE, tags: [TAGS.catalog] };
    const [all, offers] = await Promise.all([
      cachedGet<ProductPage>("/product/store/products/", next, EMPTY_PAGE, { page_size: 1 }),
      cachedGet<ProductPage>("/product/store/products/", next, EMPTY_PAGE, { on_sale: "true", page_size: 1 }),
    ]);
    return { products: all.count, offers: offers.count };
  },

  settings: () =>
    cachedGet<PublicSettings>("/product/store/settings/", { revalidate: DETAIL_REVALIDATE, tags: [TAGS.catalog] }, {}),

  countries: () =>
    cachedGet<Country[]>("/product/store/countries/", { revalidate: DETAIL_REVALIDATE, tags: [TAGS.geo] }, []),

  categories: () =>
    cachedGet<StoreCategory[]>("/product/store/categories/", { revalidate: DETAIL_REVALIDATE, tags: [TAGS.catalog] }, []),

  category: (slug: string) =>
    cachedGetOrNull<StoreCategory>(`/product/store/categories/${enc(slug)}/`, {
      revalidate: DETAIL_REVALIDATE,
      tags: [TAGS.catalog],
    }),

  products: (query: Record<string, string | number | undefined>) =>
    cachedGet<ProductPage>("/product/store/products/", { revalidate: HOME_REVALIDATE, tags: [TAGS.catalog] }, EMPTY_PAGE, query),

  productSlugs: () =>
    cachedGet<Schemas["Slugs"]>(
      "/product/store/products/slugs/",
      { revalidate: DETAIL_REVALIDATE, tags: [TAGS.catalog] },
      { products: [], categories: [] },
    ),

  product: (slug: string) =>
    cachedGetOrNull<ProductDetail>(`/product/store/products/${enc(slug)}/`, {
      revalidate: DETAIL_REVALIDATE,
      tags: [TAGS.product(slug), TAGS.catalog],
    }),

  /** The first page of approved reviews, server-rendered under the product. */
  reviews: (slug: string) =>
    cachedGet<ReviewPage>(
      `/product/store/products/${enc(slug)}/reviews/`,
      { revalidate: DETAIL_REVALIDATE, tags: [TAGS.product(slug), TAGS.catalog] },
      EMPTY_PAGE,
    ),

  posts: (page = 1) =>
    cachedGet<PostPage>("/product/blog/posts/", { revalidate: DETAIL_REVALIDATE, tags: [TAGS.blog] }, EMPTY_PAGE, { page }),

  post: (slug: string) =>
    cachedGetOrNull<PostDetail>(`/product/blog/posts/${enc(slug)}/`, { revalidate: DETAIL_REVALIDATE, tags: [TAGS.blog] }),

  /** Social sign-in providers Django accepts (cached an hour). */
  socialProviders: async (): Promise<string[]> => {
    try {
      const data = await cachedGet<Schemas["SocialProviders"]>(
        "/v1/auth/social/providers/",
        { revalidate: DETAIL_REVALIDATE, tags: ["auth-providers"] },
        { providers: [] },
      );
      return data.providers;
    } catch {
      return [];
    }
  },
};
