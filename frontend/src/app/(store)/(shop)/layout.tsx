import { announcementLines } from "@/features/shiitakee/shell/announcements";
import { StoreShell } from "@/features/shiitakee/shell/StoreShell";
import { storefrontApi } from "@/lib/api/storefront";

/** Store pages with the navbar and footer. Static: it reads cached settings, never cookies or headers. */
export default async function ShopLayout({ children }: { children: React.ReactNode }) {
  const settings = await storefrontApi.settings();
  return (
    <StoreShell whatsapp={settings.whatsapp_number ?? ""} announcements={announcementLines(settings)}>
      {children}
    </StoreShell>
  );
}
