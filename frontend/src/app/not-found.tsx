import type { Metadata } from "next";
import Link from "next/link";
import Image from "next/image";
import { storeFontVariables } from "@/features/shiitakee/fonts";
import "@/features/shiitakee/store.css";

export const metadata: Metadata = { title: "الصفحة مش موجودة · شيتاكي", robots: { index: false } };

/** The 404 for every unmatched URL. It renders in the bare root layout, so it brings the store look itself. */
export default function NotFound() {
  return (
    <div className={storeFontVariables}>
      <div className="sk">
        <main className="nf">
          <Link className="logo lnk" href="/" aria-label="شيتاكي — الرئيسية">
            <Image src="/shiitakee/img/brand/logo.webp" alt="" width={329} height={192} unoptimized loading="eager" />
          </Link>
          <div>
            <div className="nf-code">٤٠٤</div>
            <h1>الصفحة دي مش موجودة</h1>
            <p>اتأكد من الرابط، أو ارجع للرئيسية وكمّل تسوّق.</p>
          </div>
          <Link className="btn btn--lime" href="/">
            ارجع للرئيسية
          </Link>
        </main>
      </div>
    </div>
  );
}
