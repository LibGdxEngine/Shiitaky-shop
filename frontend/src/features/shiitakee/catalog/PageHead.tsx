/** The green page header used by listing, account and form pages. */
export function PageHead({ title, lead, crumbs = [] }: { title: string; lead?: React.ReactNode; crumbs?: { href: string; label: string }[] }) {
  return (
    <header className="phead">
      <div className="wrap phead-in">
        {crumbs.length ? (
          <nav className="crumbs crumbs--dark" aria-label="مسار التصفح">
            <ol>
              <li>
                <Link href="/">الرئيسية</Link>
              </li>
              {crumbs.map((c) => (
                <li key={c.href}>
                  <a href={c.href}>{c.label}</a>
                </li>
              ))}
            </ol>
          </nav>
        ) : null}
        <h1>{title}</h1>
        {lead ? <p>{lead}</p> : null}
      </div>
    </header>
  );
}import Link from "next/link";

