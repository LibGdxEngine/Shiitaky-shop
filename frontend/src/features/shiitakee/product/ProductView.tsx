import Link from "next/link";
import type { components } from "@/lib/api/generated";
import { cartProduct, categoryHref, fmt, price } from "../format";
import { ProductCard } from "../ui/ProductCard";
import { WhatsAppIcon } from "../ui/icons";
import { BuyBox } from "./BuyBox";
import { Gallery } from "./Gallery";
import { ReviewForm, ReviewsList } from "./Reviews";
import { Stars } from "./Stars";

type Detail = components["schemas"]["ProductDetail"];
type Review = components["schemas"]["Review"];

/** The product page body: gallery, buy box, description, related rail and reviews. */
export function ProductView({ product, reviews, url }: { product: Detail; reviews: Review[]; url: string }) {
  const rating = product.rating;
  const average = Number(rating.average);
  const images = product.images.length ? product.images : product.thumb ? [product.thumb] : [];
  const inStock = product.in_stock !== false;
  const share = `https://wa.me/?text=${encodeURIComponent(`${product.name}\n${url}`)}`;
  const maxCount = Math.max(1, ...Object.values(rating.distribution));

  return (
    <article className="pdp">
      <nav className="crumbs wrap" aria-label="مسار التصفح">
        <ol>
          <li>
            <Link href="/">الرئيسية</Link>
          </li>
          <li>
            <a href="/shop">المتجر</a>
          </li>
          {product.breadcrumb.map((c) => (
            <li key={c.id}>
              <a href={categoryHref(c.slug)}>{c.name}</a>
            </li>
          ))}
          <li aria-current="page">{product.name}</li>
        </ol>
      </nav>

      <div className="wrap pdp-top">
        <Gallery images={images} name={product.name} />
        <div className="pdp-info">
          {product.breadcrumb.at(-1) ? <p className="sc-cat">{product.breadcrumb.at(-1)!.name}</p> : null}
          <h1>{product.name}</h1>
          {rating.count > 0 ? (
            <a className="pdp-rating" href="#reviews">
              <Stars value={average} label={`التقييم ${average.toFixed(1)} من 5`} />
              <span className="num">{average.toFixed(1)}</span>
              <span>({fmt(rating.count)} تقييم)</span>
            </a>
          ) : null}
          <div className="pdp-price">
            <b className="num">
              {fmt(price(product.price))} <i>ج.م</i>
            </b>
            {product.on_sale ? (
              <>
                <s className="num">
                  <span className="sr-only">السعر قبل الخصم </span>
                  {fmt(price(product.regular_price))}
                </s>
                {product.discount_percent ? <span className="badge badge--static">خصم {product.discount_percent}%</span> : null}
              </>
            ) : null}
          </div>
          <p className={`stock${inStock ? "" : " is-out"}`}>
            {inStock
              ? product.low_stock_remaining
                ? `متاح · فاضل ${fmt(product.low_stock_remaining)} بس`
                : "متاح"
              : "خلصان دلوقتي"}
          </p>
          {product.short_description ? <p className="pdp-short">{product.short_description}</p> : null}
          <BuyBox product={cartProduct(product)} inStock={inStock} />
          <ul className="pdp-trust">
            <li>الدفع عند الاستلام</li>
            <li>توصيل لكل محافظات مصر لحد باب البيت</li>
            <li>اسألنا عن المنتج على واتساب قبل ما تطلب</li>
          </ul>
          <a className="more lnk" href={share}>
            <WhatsAppIcon size={18} />
            <span>شارك على واتساب</span>
          </a>
        </div>
      </div>

      {product.description_html ? (
        <section className="wrap sec sec--tight" aria-labelledby="desc-h">
          <h2 id="desc-h" className="h2">
            عن المنتج
          </h2>
          {/* Sanitised by Django (ProseEditorField sanitize=True) before it is stored. */}
          <div className="prose" dangerouslySetInnerHTML={{ __html: product.description_html }} />
        </section>
      ) : null}

      {product.related.length ? (
        <section className="wrap sec sec--tight" aria-labelledby="rel-h">
          <div className="sec-head">
            <h2 id="rel-h">منتجات ممكن تعجبك</h2>
          </div>
          <div className="rail">
            {product.related.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
        </section>
      ) : null}

      <section id="reviews" className="wrap sec sec--tight reviews" aria-labelledby="rev-h">
        <div className="sec-head">
          <h2 id="rev-h">التقييمات</h2>
        </div>
        <div className="reviews-grid">
          <div className="panel rating-box">
            {rating.count > 0 ? (
              <>
                <div className="rating-big">
                  <b className="num">{average.toFixed(1)}</b>
                  <Stars value={average} size={18} />
                  <span>{fmt(rating.count)} تقييم</span>
                </div>
                <ul className="dist reveal" aria-label="توزيع التقييمات">
                  {["5", "4", "3", "2", "1"].map((stars) => {
                    const count = rating.distribution[stars] ?? 0;
                    return (
                      <li key={stars} aria-label={`${stars} نجوم: ${count}`}>
                        <span className="num">{stars}★</span>
                        <span className="bar" aria-hidden="true">
                          <i style={{ "--v": count / maxCount } as React.CSSProperties} />
                        </span>
                        <span className="num">{fmt(count)}</span>
                      </li>
                    );
                  })}
                </ul>
              </>
            ) : (
              <p className="note">المنتج ده لسه ملوش تقييمات.</p>
            )}
            <ReviewForm slug={product.slug ?? ""} />
          </div>
          <div>
            <ReviewsList slug={product.slug ?? ""} initial={reviews} total={rating.count} />
          </div>
        </div>
      </section>
    </article>
  );
}
