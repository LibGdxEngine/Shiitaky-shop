import type { MetadataRoute } from "next";
import { SITE_DESCRIPTION, SITE_NAME, SITE_NAME_EN, THEME_COLOR } from "@/features/shiitakee/seo";

/** The installable-app manifest; shortcuts are deeplinks from the home-screen icon's long-press menu. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: `${SITE_NAME} | ${SITE_NAME_EN}`,
    short_name: SITE_NAME,
    description: SITE_DESCRIPTION,
    lang: "ar",
    dir: "rtl",
    start_url: "/?utm_source=pwa",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    theme_color: THEME_COLOR,
    background_color: THEME_COLOR,
    categories: ["shopping", "health", "food"],
    icons: [
      { src: "/brand/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/brand/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/brand/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "المتجر", url: "/shop", icons: [{ src: "/brand/icon-192.png", sizes: "192x192" }] },
      { name: "العروض", url: "/shop?sale=1", icons: [{ src: "/brand/icon-192.png", sizes: "192x192" }] },
      { name: "السلة", url: "/cart", icons: [{ src: "/brand/icon-192.png", sizes: "192x192" }] },
      { name: "المدونة", url: "/blog", icons: [{ src: "/brand/icon-192.png", sizes: "192x192" }] },
    ],
  };
}
