import { afterEach, expect, it, vi } from "vitest";
import { storefrontApi } from "@/lib/api/storefront";
import sitemap from "@/app/sitemap";

vi.mock("@/lib/api/storefront", () => ({ storefrontApi: { productSlugs: vi.fn(), posts: vi.fn() } }));

afterEach(() => vi.unstubAllEnvs());

it("lists products with absolute, encoded URLs and their main image", async () => {
  vi.stubEnv("SITE_URL", "https://shop.example/");
  vi.mocked(storefrontApi.productSlugs).mockResolvedValue({
    products: [
      { slug: "عسل", updated_at: "2026-12-01T00:00:00Z", image: "/media/r/honey.webp" },
      { slug: "plain", updated_at: "2026-12-01T00:00:00Z", image: null },
    ],
    categories: [{ slug: "أعشاب", updated_at: "2026-12-01T00:00:00Z" }],
  } as never);
  vi.mocked(storefrontApi.posts).mockResolvedValue({ count: 0, results: [] } as never);

  const entries = await sitemap();
  const honey = entries.find((e) => e.url.includes(encodeURIComponent("عسل")));
  expect(honey).toMatchObject({ url: `https://shop.example/products/${encodeURIComponent("عسل")}`, images: ["https://shop.example/media/r/honey.webp"] });
  expect(entries.find((e) => e.url.endsWith("/products/plain"))).not.toHaveProperty("images");
  expect(entries.map((e) => e.url)).toContain(`https://shop.example/categories/${encodeURIComponent("أعشاب")}`);
  expect(entries[0].url).toBe("https://shop.example/");
  for (const path of ["/shipping-policy", "/refund-policy", "/privacy-policy"]) {
    expect(entries.map((e) => e.url)).toContain(`https://shop.example${path}`);
  }
});
