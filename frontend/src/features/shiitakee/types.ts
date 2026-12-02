import type { components } from "@/lib/api/generated";

/** Storefront payload shapes, straight from Django's OpenAPI schema. */
export type Home = components["schemas"]["Home"];
export type HomeTab = components["schemas"]["HomeTab"];
export type HomePost = components["schemas"]["HomePost"];
export type HeroProduct = components["schemas"]["HeroProduct"];
export type ProductCardData = components["schemas"]["ProductCard"];
export type StoreCategory = components["schemas"]["Category"];
export type StoreImage = components["schemas"]["Image"];
export type { CatalogStats } from "@/lib/api/storefront";
