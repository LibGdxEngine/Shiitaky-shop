import type { CartProduct } from "./cart/cart-store";
import type { ProductCardData } from "./types";

/** Latin digits with thousands separators, as on the rest of the store and in WhatsApp orders. */
export const fmt = (n: number) => n.toLocaleString("en-US");

/** Decimal strings from the API ("1200.00") to numbers for display. */
export const price = (value: string) => Number(value) || 0;

/** The first value of a page's search param, "" when it is absent. */
export const firstParam = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value) ?? "";

/**
 * Route params for Arabic slugs may arrive percent-encoded; decode once, and keep a value that is
 * not valid percent-encoding as it is (a literal "%" in a slug).
 */
export function decodeSlug(raw: string): string {
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export const productHref = (slug = "") => `/products/${encodeURIComponent(slug)}`;
export const categoryHref = (slug = "") => `/categories/${encodeURIComponent(slug)}`;
export const blogHref = (slug: string) => `/blog/${encodeURIComponent(slug)}`;

const SIZE = /[\s\-–·]*(\d+(?:[.,]\d+)?)\s*(مل|جم|جرام|كجم|كيلو|gm|g|ml|تابلت|كبسولة|كبسولات|ظرف|قطعة)\s*$/i;

/**
 * Splits an imported name such as "الشيلاجيت -سائل-30مل" into a title and a size
 * ("الشيلاجيت سائل", "30 مل") for the hero. Names without a trailing size keep the whole name.
 */
export function splitName(name: string): { title: string; size: string } {
  const match = name.match(SIZE);
  const rest = match ? name.slice(0, match.index) : name;
  const title = rest.replace(/\s*[-–]\s*/g, " ").replace(/\s+/g, " ").trim();
  return { title: title || name.trim(), size: match ? `${match[1]} ${match[2]}` : "" };
}

/** The first sentence of a description, short enough for the hero card. */
export function blurb(text = "", max = 110): string {
  const first = text.split(/(?<=[.!؟?])\s|\n/)[0]?.trim() ?? "";
  return first.length > max ? `${first.slice(0, max).replace(/\s+\S*$/, "")}…` : first;
}

/** "201026269640" → "01026269640", the way Egyptians write a local mobile number. */
export const localPhone = (international: string) =>
  international.startsWith("20") ? `0${international.slice(2)}` : international;

/** The snapshot a cart line keeps for display until the next quote. */
export function cartProduct(product: ProductCardData): CartProduct {
  const image = product.thumb;
  return {
    product_id: product.id,
    slug: product.slug ?? "",
    name: product.name,
    thumb: image ? image.renditions["320"] ?? image.src : null,
    unit_price: product.price,
    regular_price: product.regular_price,
  };
}
