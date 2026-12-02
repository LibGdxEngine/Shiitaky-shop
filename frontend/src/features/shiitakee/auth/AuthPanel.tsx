/** The store's sign-in frame: the form card beside a short brand panel. */
export function AuthPanel({
  title,
  lead,
  footer,
  children,
}: {
  title: string;
  lead: string;
  footer?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="auth wrap">
      <section className="auth-card" aria-labelledby="auth-h">
        <h1 id="auth-h">{title}</h1>
        <p className="auth-lead">{lead}</p>
        {children}
        {footer ? <p className="auth-foot">{footer}</p> : null}
      </section>
      <aside className="auth-side" aria-hidden="true">
        <p className="eyebrow">شيتاكي · من الطبيعة لبيتك</p>
        <p className="auth-quote">حسابك بيحفظ بيانات التوصيل والمفضلة، وتتابع طلباتك من مكان واحد.</p>
        <ul>
          <li>الدفع عند الاستلام</li>
          <li>توصيل لكل محافظات مصر</li>
          <li>الشراء من غير حساب متاح دايماً</li>
        </ul>
      </aside>
    </div>
  );
}

/** Google shows only when Django accepts it and NextAuth has its OAuth client configured. */
export function googleConfigured(providers: string[]): boolean {
  return providers.includes("google") && Boolean(process.env.GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_SECRET);
}
