/** Plain-link pagination (works without JS) for the dynamic listing pages. */
export function Pager({ page, total, pageSize, href }: { page: number; total: number; pageSize: number; href: (page: number) => string }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  const around = [...new Set([1, page - 1, page, page + 1, pages])].filter((p) => p >= 1 && p <= pages).sort((a, b) => a - b);
  return (
    <nav className="pager" aria-label="الصفحات">
      {page > 1 ? (
        <a className="pager-step" href={href(page - 1)} rel="prev">
          السابق
        </a>
      ) : null}
      {around.map((p, i) => (
        <span key={p} className="pager-group">
          {i > 0 && p - around[i - 1] > 1 ? <span aria-hidden="true">…</span> : null}
          <a className={`num${p === page ? " is-current" : ""}`} href={href(p)} aria-current={p === page ? "page" : undefined}>
            {p}
          </a>
        </span>
      ))}
      {page < pages ? (
        <a className="pager-step" href={href(page + 1)} rel="next">
          التالي
        </a>
      ) : null}
    </nav>
  );
}
