import type { MetadataRoute } from "next";
import { siteUrl } from "@/features/shiitakee/seo";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/account", "/checkout", "/cart", "/wishlist", "/login", "/signup", "/forgot-password", "/dashboard", "/dev", "/pricing", "/api/"],
    },
    sitemap: `${siteUrl()}/sitemap.xml`,
    host: siteUrl(),
  };
}
