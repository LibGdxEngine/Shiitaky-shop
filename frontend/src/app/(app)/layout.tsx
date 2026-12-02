import type { Metadata } from "next";
import { readex } from "@/features/app/fonts";
import "../globals.css";
import SessionProvider from "@/components/SessionProvider";
import { SITE_DESCRIPTION, SITE_NAME, SITE_TAGLINE, siteUrl } from "@/features/shiitakee/seo";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl()),
  applicationName: SITE_NAME,
  title: {
    default: `${SITE_NAME} — ${SITE_TAGLINE}`,
    template: `%s · ${SITE_NAME}`,
  },
  description: SITE_DESCRIPTION,
  // Dashboard, pricing and dev tools are for signed-in users, not search results.
  robots: { index: false, follow: false },
};

/** Dashboard, pricing and dev pages: Readex, the Tailwind theme and the NextAuth session. */
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className={`${readex.variable} min-h-full bg-paper font-sans text-ink`}>
      <SessionProvider>{children}</SessionProvider>
    </div>
  );
}
