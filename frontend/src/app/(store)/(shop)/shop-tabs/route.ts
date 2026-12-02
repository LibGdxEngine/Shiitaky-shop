import { storefrontApi } from "@/lib/api/storefront";

/**
 * The landing page's shop tabs after the first, as `{ [tabKey]: ProductCard[] }`. The page
 * server-renders only the first tab; the rest load from here on demand, so they stay out of the
 * landing page's HTML and RSC payload. Cached like `/` and refreshed by the same catalog tag.
 */
export const revalidate = 300;

export async function GET() {
  const home = await storefrontApi.home();
  const tabs = Object.fromEntries(home.tabs.filter((t) => t.products.length).slice(1).map((t) => [t.key, t.products]));
  return Response.json(tabs);
}
