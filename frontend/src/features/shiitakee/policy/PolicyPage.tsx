import Link from "next/link";
import { PageHead } from "../catalog/PageHead";
import { STORE_ADDRESS_EN, STORE_ADDRESS_FULL, STORE_PHONE, intlPhone } from "../contact";
import { SITE_NAME, SITE_NAME_EN } from "../seo";
import { POLICIES, POLICY_UPDATED, policy, type PolicyHref } from "./policies";

/** How to reach the store, in the page's language. */
function Contact({ whatsapp, en = false }: { whatsapp: string; en?: boolean }) {
  return (
    <address className="policy-contact">
      <strong>{en ? SITE_NAME_EN : SITE_NAME}</strong>
      <span>
        {en ? "Address: " : "العنوان: "}
        {en ? STORE_ADDRESS_EN : STORE_ADDRESS_FULL}
      </span>
      <span>
        {en ? "Phone: " : "الهاتف: "}
        <a href={`tel:+${STORE_PHONE}`} dir="ltr">
          {intlPhone(STORE_PHONE)}
        </a>
      </span>
      {whatsapp ? (
        <span>
          {en ? "WhatsApp: " : "واتساب: "}
          <a href={`https://wa.me/${whatsapp}`} dir="ltr">
            {intlPhone(whatsapp)}
          </a>
        </span>
      ) : null}
    </address>
  );
}

/**
 * The frame of a policy page: the Arabic text, then the same policy in English, each closed by
 * the store's address and phone, and links to the other policies.
 */
export function PolicyPage({
  href,
  lead,
  whatsapp,
  children,
  english,
}: {
  href: PolicyHref;
  lead: string;
  whatsapp: string;
  /** The Arabic text. */
  children: React.ReactNode;
  english: React.ReactNode;
}) {
  const { title, titleEn } = policy(href);
  return (
    <>
      <PageHead title={title} lead={lead} />
      <div className="wrap sec sec--page policy">
        <section className="prose" aria-label={title}>
          {children}
          <h2>تواصل معنا</h2>
          <Contact whatsapp={whatsapp} />
        </section>
        <section className="prose policy-en" lang="en" dir="ltr" aria-label={titleEn}>
          <h2 className="policy-en-title">{titleEn}</h2>
          {english}
          <h2>Contact us</h2>
          <Contact whatsapp={whatsapp} en />
        </section>
        <nav className="policy-links" aria-label="سياسات المتجر">
          {POLICIES.filter((p) => p.href !== href).map((p) => (
            <Link key={p.href} className="more lnk" href={p.href}>
              {p.title}
            </Link>
          ))}
        </nav>
        <p className="note">
          آخر تحديث: <time dateTime={POLICY_UPDATED.iso}>{POLICY_UPDATED.ar}</time>
          {" · "}
          <span lang="en" dir="ltr">
            Last updated: {POLICY_UPDATED.en}
          </span>
        </p>
      </div>
    </>
  );
}
