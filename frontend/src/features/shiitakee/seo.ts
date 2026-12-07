import type { Metadata } from "next";

/**
 * One home for the storefront's SEO facts. Next merges metadata shallowly, so a page that sets
 * `openGraph` drops the layout's; pages build theirs with `pageMetadata` to keep the site name,
 * locale, absolute URL and a share image on every preview.
 */
export const SITE_NAME = "شيتاكي";
export const SITE_NAME_EN = "Shiitake";
export const SITE_TAGLINE = "مكملات صحية طبيعية لكل احتياج";
export const SITE_DESCRIPTION =
  "شيتاكي: مكملات صحية وتركيبات طبيعية لكل احتياج: الهضم والقولون، تنظيم السكر، الضغط، المناعة والطاقة. ومعاها عسل طبيعي، أعشاب وزيوت خام. توصيل لكل محافظات مصر والدفع عند الاستلام.";
export const SITE_LOCALE = "ar_EG";
export const THEME_COLOR = "#343A12";
export const LOGO_PATH = "/shiitakee/img/brand/logo.webp";
export const DEFAULT_OG_IMAGE = { url: "/brand/og-default.png", width: 1200, height: 630, alt: `${SITE_NAME} — ${SITE_TAGLINE}` };
export const FACEBOOK_URL = "https://facebook.com/profile.php?id=61551621464440";

/** The public origin, without a trailing slash. */
export const siteUrl = () => (process.env.SITE_URL || "http://localhost").replace(/\/+$/, "");

/** `/products/عسل` → `https://site/products/%D8%B9...`; already-absolute URLs pass through. */
export function absoluteUrl(path = "/"): string {
  if (/^https?:\/\//i.test(path)) return path;
  return `${siteUrl()}${path.startsWith("/") ? path : `/${path}`}`;
}

type PageMetaInput = {
  title?: Metadata["title"];
  description?: string | null;
  /** Site-relative canonical path, already encoded (use productHref and friends). */
  path: string;
  image?: string | null;
  imageAlt?: string;
  type?: "website" | "article";
  noindex?: boolean;
  /** Extra Open Graph fields, such as article publish dates. */
  openGraph?: Record<string, unknown>;
};

/** Canonical, Open Graph and Twitter card for one page, with the site defaults filled in. */
export function pageMetadata({ title, description, path, image, imageAlt, type = "website", noindex, openGraph }: PageMetaInput): Metadata {
  // Share cards show no tab template, so plain titles get the brand appended here.
  const ogTitle =
    typeof title === "string" ? `${title} · ${SITE_NAME}` : title && "absolute" in title ? title.absolute : SITE_NAME;
  const images = image ? [{ url: absoluteUrl(image), alt: imageAlt || ogTitle }] : [DEFAULT_OG_IMAGE];
  const desc = description || undefined;
  return {
    title,
    description: desc,
    alternates: { canonical: path },
    openGraph: {
      siteName: SITE_NAME,
      locale: SITE_LOCALE,
      type,
      url: path,
      title: ogTitle,
      description: desc,
      images,
      ...openGraph,
    } as Metadata["openGraph"],
    twitter: { card: "summary_large_image", title: ogTitle, description: desc, images: images.map((i) => i.url) },
    ...(noindex ? { robots: { index: false, follow: true } } : {}),
  };
}

/** A JSON-LD payload safe to drop into a <script> tag: `<` is escaped so it cannot close the tag. */
export const jsonLd = (data: unknown) => JSON.stringify(data).replace(/</g, "\\u003c");

/** schema.org BreadcrumbList from (name, path) pairs, home first. */
export function breadcrumbLd(items: { name: string; path: string }[]) {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((item, index) => ({
      "@type": "ListItem",
      position: index + 1,
      name: item.name,
      item: absoluteUrl(item.path),
    })),
  };
}
