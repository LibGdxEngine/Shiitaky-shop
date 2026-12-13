/** The store's policy pages, in the order the footer lists them. */
export const POLICIES = [
  { href: "/shipping-policy", label: "الشحن والتوصيل", title: "سياسة الشحن والتوصيل", titleEn: "Shipping Policy" },
  { href: "/refund-policy", label: "الاسترجاع", title: "سياسة الاسترجاع والاستبدال", titleEn: "Refund & Return Policy" },
  { href: "/privacy-policy", label: "الخصوصية", title: "سياسة الخصوصية", titleEn: "Privacy Policy" },
] as const;

export type PolicyHref = (typeof POLICIES)[number]["href"];

export const policy = (href: PolicyHref) => POLICIES.find((p) => p.href === href)!;

/** Shown on every policy page; change it whenever a policy's terms change. */
export const POLICY_UPDATED = { iso: "2026-12-13", ar: "13 ديسمبر 2026", en: "13 December 2026" };
