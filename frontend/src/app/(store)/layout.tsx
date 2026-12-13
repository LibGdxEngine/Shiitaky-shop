import type { Metadata, Viewport } from "next";
import { storeFontVariables } from "@/features/shiitakee/fonts";
import { MarketingTags } from "@/features/shiitakee/MarketingTags";
import { MudrikWidget } from "@/features/shiitakee/MudrikWidget";
import {
  DEFAULT_OG_IMAGE,
  SITE_DESCRIPTION,
  SITE_LOCALE,
  SITE_NAME,
  SITE_NAME_EN,
  SITE_TAGLINE,
  THEME_COLOR,
  siteUrl,
} from "@/features/shiitakee/seo";
import "@/features/shiitakee/store.css";

const verification: Metadata["verification"] = {
  google: process.env.GOOGLE_SITE_VERIFICATION || undefined,
  other: {
    ...(process.env.BING_SITE_VERIFICATION ? { "msvalidate.01": process.env.BING_SITE_VERIFICATION } : {}),
    ...(process.env.FACEBOOK_DOMAIN_VERIFICATION
      ? { "facebook-domain-verification": process.env.FACEBOOK_DOMAIN_VERIFICATION }
      : {}),
  },
};

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl()),
  applicationName: SITE_NAME,
  title: {
    default: `${SITE_NAME} — ${SITE_TAGLINE}`,
    template: `%s · ${SITE_NAME}`,
  },
  description: SITE_DESCRIPTION,
  keywords: [
    "شيتاكي",
    SITE_NAME_EN,
    "مكملات غذائية",
    "مكملات صحية طبيعية",
    "القولون",
    "تنظيم السكر",
    "المناعة",
    "أعشاب",
    "عسل طبيعي",
    "ماتشا",
    "زيوت طبيعية",
    "جلوتين فري",
    "الدفع عند الاستلام",
    "مصر",
  ],
  creator: SITE_NAME,
  publisher: SITE_NAME,
  category: "health",
  openGraph: {
    siteName: SITE_NAME,
    locale: SITE_LOCALE,
    type: "website",
    title: `${SITE_NAME} — ${SITE_TAGLINE}`,
    description: SITE_DESCRIPTION,
    images: [DEFAULT_OG_IMAGE],
  },
  twitter: {
    card: "summary_large_image",
    title: `${SITE_NAME} — ${SITE_TAGLINE}`,
    description: SITE_DESCRIPTION,
    images: [DEFAULT_OG_IMAGE.url],
  },
  appleWebApp: { capable: true, title: SITE_NAME, statusBarStyle: "black-translucent" },
  formatDetection: { telephone: false, email: false, address: false },
  verification,
};

export const viewport: Viewport = {
  themeColor: THEME_COLOR,
  colorScheme: "light",
};

/**
 * The storefront: its fonts and CSS, and deliberately no NextAuth SessionProvider, so guests
 * make no /api/auth/session request. Cart and wishlist are localStorage stores read with
 * useSyncExternalStore, so they need no provider either.
 */
export default function StoreLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className={storeFontVariables}>
      {children}
      <MarketingTags />
      <MudrikWidget />
    </div>
  );
}
