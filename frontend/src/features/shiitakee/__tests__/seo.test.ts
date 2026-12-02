import { afterEach, expect, it, vi } from "vitest";
import { productHref } from "../format";
import { DEFAULT_OG_IMAGE, SITE_NAME, absoluteUrl, breadcrumbLd, jsonLd, pageMetadata, siteUrl } from "../seo";

afterEach(() => vi.unstubAllEnvs());

it("builds absolute URLs from SITE_URL without doubled slashes", () => {
  vi.stubEnv("SITE_URL", "https://shop.example//");
  expect(siteUrl()).toBe("https://shop.example");
  expect(absoluteUrl("/shop")).toBe("https://shop.example/shop");
  expect(absoluteUrl("blog")).toBe("https://shop.example/blog");
  expect(absoluteUrl("https://cdn.example/a.webp")).toBe("https://cdn.example/a.webp");
});

it("keeps Arabic slugs percent-encoded in canonical deeplinks", () => {
  vi.stubEnv("SITE_URL", "https://shop.example");
  expect(absoluteUrl(productHref("عسل سدر"))).toBe(`https://shop.example/products/${encodeURIComponent("عسل سدر")}`);
});

it("fills site defaults into every page's share preview", () => {
  vi.stubEnv("SITE_URL", "https://shop.example");
  const meta = pageMetadata({ title: "المتجر", description: "وصف", path: "/shop" });
  expect(meta.alternates).toEqual({ canonical: "/shop" });
  expect(meta.openGraph).toMatchObject({ siteName: SITE_NAME, locale: "ar_EG", url: "/shop", title: `المتجر · ${SITE_NAME}`, images: [DEFAULT_OG_IMAGE] });
  expect(meta.twitter).toMatchObject({ card: "summary_large_image", images: [DEFAULT_OG_IMAGE.url] });
  expect(meta.robots).toBeUndefined();

  const product = pageMetadata({ title: "عسل", path: "/products/x", image: "/media/r/a.webp", noindex: true });
  expect(product.openGraph).toMatchObject({ images: [{ url: "https://shop.example/media/r/a.webp", alt: `عسل · ${SITE_NAME}` }] });
  expect(product.robots).toEqual({ index: false, follow: true });
});

it("escapes `<` so JSON-LD cannot close its script tag", () => {
  const out = jsonLd({ name: "</script><script>alert(1)</script>" });
  expect(out).not.toContain("<");
  expect(JSON.parse(out).name).toBe("</script><script>alert(1)</script>");
});

it("numbers breadcrumb items with absolute URLs", () => {
  vi.stubEnv("SITE_URL", "https://shop.example");
  expect(breadcrumbLd([{ name: "الرئيسية", path: "/" }, { name: "المتجر", path: "/shop" }]).itemListElement).toEqual([
    { "@type": "ListItem", position: 1, name: "الرئيسية", item: "https://shop.example/" },
    { "@type": "ListItem", position: 2, name: "المتجر", item: "https://shop.example/shop" },
  ]);
});
