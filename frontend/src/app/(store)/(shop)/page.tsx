import type { Metadata } from "next";
import { HomeView } from "@/features/shiitakee/home/HomeView";
import {
  FACEBOOK_URL,
  LOGO_PATH,
  SITE_DESCRIPTION,
  SITE_NAME,
  SITE_NAME_EN,
  SITE_TAGLINE,
  absoluteUrl,
  jsonLd,
  pageMetadata,
} from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

/** ISR: Django's tag revalidation refreshes `/` on admin saves; this is the fallback window. */
export const revalidate = 300;

export const metadata: Metadata = pageMetadata({
  title: { absolute: `${SITE_NAME} — ${SITE_TAGLINE}` },
  description: SITE_DESCRIPTION,
  path: "/",
});

export default async function HomePage() {
  const [home, stats] = await Promise.all([storefrontApi.home(), storefrontApi.catalogStats()]);
  const whatsapp = home.settings.whatsapp_number ?? "";
  const organization = {
    "@context": "https://schema.org",
    "@type": ["Organization", "Store"],
    "@id": absoluteUrl("/#organization"),
    name: SITE_NAME,
    alternateName: SITE_NAME_EN,
    url: absoluteUrl("/"),
    logo: absoluteUrl(LOGO_PATH),
    image: absoluteUrl(LOGO_PATH),
    description: SITE_DESCRIPTION,
    sameAs: [FACEBOOK_URL, ...(whatsapp ? [`https://wa.me/${whatsapp}`] : [])],
    address: { "@type": "PostalAddress", addressCountry: "EG" },
    geo: { "@type": "GeoCoordinates", latitude: 30.215385, longitude: 31.453091 },
    paymentAccepted: "Cash on delivery",
    currenciesAccepted: "EGP",
    ...(whatsapp
      ? { contactPoint: { "@type": "ContactPoint", telephone: `+${whatsapp.replace(/^\+/, "")}`, contactType: "customer service", availableLanguage: ["ar"] } }
      : {}),
  };
  const website = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    "@id": absoluteUrl("/#website"),
    name: SITE_NAME,
    alternateName: SITE_NAME_EN,
    url: absoluteUrl("/"),
    inLanguage: "ar",
    publisher: { "@id": absoluteUrl("/#organization") },
    potentialAction: {
      "@type": "SearchAction",
      target: { "@type": "EntryPoint", urlTemplate: `${absoluteUrl("/search")}?q={search_term_string}` },
      "query-input": "required name=search_term_string",
    },
  };
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd([organization, website]) }} />
      <HomeView home={home} stats={stats} />
    </>
  );
}
