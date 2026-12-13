import Link from "next/link";
import Image from "next/image";
import { AccountSlot } from "../account/AccountSlot";
import { CartAnnouncer, CartButton } from "../cart/CartButton";
import { STORE_ADDRESS_FULL, STORE_PHONE, intlPhone } from "../contact";
import { TabLink } from "../home/TabLink";
import { POLICIES } from "../policy/policies";
import { SearchBox } from "../search/SearchBox";
import { WishlistButton } from "../wishlist/WishlistButton";
import { DEFAULT_ANNOUNCEMENTS } from "./announcements";
import { NavShell } from "./NavShell";
import { ScrollReveal } from "./ScrollReveal";

function SiteNav({ announcements }: { announcements: string[] }) {
  return (
    <NavShell announcements={announcements}>
      <Link className="logo lnk" href="/#top" aria-label="شيتاكي — الرئيسية">
        {/* The link's aria-label names it; the wordmark itself is decorative. */}
        <Image src="/shiitakee/img/brand/logo.webp" alt="" width={329} height={192} unoptimized loading="eager" />
      </Link>
      <SearchBox />
      <div className="nav-links" id="nav-links">
        <Link className="lnk" href="/">
          الرئيسية
        </Link>
        <Link className="lnk" href="/shop">
          المتجر
        </Link>
        <Link className="lnk" href="/#categories">
          الأقسام
        </Link>
        <TabLink className="lnk" tab="offers">
          العروض
        </TabLink>
        <Link className="lnk" href="/#consult">
          الاستشارات
        </Link>
        <Link className="lnk" href="/blog">
          المدونة
        </Link>
      </div>
      {/* RTL: the first child sits rightmost, so the cart lands nearest the links, profile at the edge. */}
      <div className="nav-actions">
        <CartButton />
        <WishlistButton />
        <AccountSlot />
      </div>
    </NavShell>
  );
}

function SiteFooter({ whatsapp }: { whatsapp: string }) {
  return (
    <footer className="foot">
      <div className="wrap foot-in">
        <div className="partner">
          <p>بنكبر بفروع ووكلاء وموزعين، وبندوّر على شركاء نجاح يؤمنوا بالنمو المستدام.</p>
          <Link className="btn btn--ghost" href="/#top" style={{ minHeight: 48, padding: "0 22px" }}>
            الشراكة والاستثمار
          </Link>
        </div>
        <div className="foot-cols">
          <div className="foot-col">
            <span
              style={{
                padding: 0,
                fontFamily: "var(--display)",
                fontWeight: 800,
                fontSize: 24,
                color: "var(--cream)",
              }}
            >
              شيتاكي
            </span>
            <span style={{ fontSize: 14, maxWidth: 260 }}>في شيتاكي نؤمن بأن الصحة تبدأ من الطبيعة.</span>
          </div>
          <div className="foot-col">
            <strong>تسوّق</strong>
            <Link className="lnk" href="/shop">
              كل المنتجات
            </Link>
            <Link className="lnk" href="/#categories">
              كل الأقسام
            </Link>
            <TabLink className="lnk" tab="best">
              الأكثر مبيعاً
            </TabLink>
            <TabLink className="lnk" tab="offers">
              العروض
            </TabLink>
            <Link className="lnk" href="/blog">
              المدونة
            </Link>
          </div>
          <div className="foot-col">
            <strong>السياسات</strong>
            {POLICIES.map((p) => (
              <Link key={p.href} className="lnk" href={p.href}>
                {p.label}
              </Link>
            ))}
          </div>
          <div className="foot-col">
            <strong>تواصل</strong>
            <address className="foot-addr">{STORE_ADDRESS_FULL}</address>
            <a className="lnk" href={`tel:+${STORE_PHONE}`}>
              هاتف: <span dir="ltr">{intlPhone(STORE_PHONE)}</span>
            </a>
            <Link className="lnk" href="/#branch">
              الفرع
            </Link>
            <Link className="lnk" href="/#consult">
              الاستشارات
            </Link>
            {whatsapp ? (
              <a className="lnk" href={`https://wa.me/${whatsapp}`}>
                واتساب
              </a>
            ) : null}
            <a className="lnk" href="https://facebook.com/profile.php?id=61551621464440">
              فيسبوك
            </a>
            <span>إنستجرام · تيك توك</span>
          </div>
        </div>
        <p className="legal">© 2026 شيتاكي · سجل تجاري وبطاقة ضريبية</p>
      </div>
    </footer>
  );
}

/** The storefront frame: top bar, sticky navbar, footer and the cart live region. */
export function StoreShell({
  whatsapp,
  announcements = DEFAULT_ANNOUNCEMENTS,
  children,
}: {
  whatsapp: string;
  announcements?: string[];
  children: React.ReactNode;
}) {
  return (
    <ScrollReveal className="sk">
      <a className="skip" href="#main">
        تخطَّ إلى المحتوى
      </a>
      <SiteNav announcements={announcements} />
      <main id="main">{children}</main>
      <SiteFooter whatsapp={whatsapp} />
      <CartAnnouncer />
    </ScrollReveal>
  );
}
