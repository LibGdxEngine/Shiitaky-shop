import type { Metadata } from "next";
import { safeCallback } from "@/features/shiitakee/account/callback";
import { firstParam } from "@/features/shiitakee/format";
import { requireSession } from "@/features/shiitakee/account/guard";
import { WelcomeView } from "@/features/shiitakee/account/WelcomeView";

export const metadata: Metadata = { title: "أهلاً بيك", robots: { index: false } };

/** Every sign-in lands here (credentials and Google); it routes incomplete profiles to /account/complete. */
export default async function WelcomePage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const raw = (await searchParams).callbackUrl;
  const callbackUrl = safeCallback(firstParam(raw));
  await requireSession(`/account/welcome?callbackUrl=${encodeURIComponent(callbackUrl)}`);
  return (
    <div className="wrap sec sec--page">
      <WelcomeView callbackUrl={callbackUrl} />
    </div>
  );
}
