import Link from "next/link";

/** 404 inside the storefront (an unknown product, category or post): keeps the navbar and footer. */
export default function StoreNotFound() {
  return (
    <div className="wrap sec sec--page">
      <div className="panel empty nf-inline">
        <div className="nf-code">٤٠٤</div>
        <h1>الصفحة دي مش موجودة</h1>
        <p>ممكن المنتج اتشال أو الرابط اتغير. دوّر عليه من البحث فوق، أو تصفّح المتجر.</p>
        <div className="panel-actions">
          <Link className="btn btn--green" href="/shop">
            تصفّح المتجر
          </Link>
          <Link className="more lnk" href="/">
            الرئيسية
          </Link>
        </div>
      </div>
    </div>
  );
}
