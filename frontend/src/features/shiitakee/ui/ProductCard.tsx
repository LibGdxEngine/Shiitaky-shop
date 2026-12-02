import { AddToCartButton } from "../cart/AddToCartButton";
import { cartProduct, fmt, price, productHref } from "../format";
import type { ProductCardData } from "../types";
import { HeartToggle } from "../wishlist/HeartToggle";
import { ResponsiveImage } from "./ResponsiveImage";

const SIZES = "(max-width: 560px) 46vw, (max-width: 1200px) 30vw, 280px";

/** The one product card used across the store: image, name, rating, price, heart and add. */
export function ProductCard({ product, category }: { product: ProductCardData; category?: string }) {
  const rating = Number(product.rating_average);
  const label = category ?? product.category_name;
  return (
    <article className="card">
      <div className="card-media">
        <ResponsiveImage image={product.thumb} sizes={SIZES} alt="" />
        {product.on_sale && product.discount_percent ? <span className="badge">خصم {product.discount_percent}%</span> : null}
        <HeartToggle productId={product.id} name={product.name} />
      </div>
      <div className="card-body">
        {label ? <span className="card-cat">{label}</span> : null}
        {/* The link's ::after covers the card, so the whole card is the target. */}
        <h3 className="card-name">
          <a href={productHref(product.slug)}>{product.name}</a>
        </h3>
        {product.review_count > 0 ? (
          <span className="card-cat" aria-label={`التقييم ${rating.toFixed(1)} من 5، ${product.review_count} تقييم`}>
            ★ {rating.toFixed(1)} ({fmt(product.review_count)})
          </span>
        ) : null}
        <div className="card-price">
          <b>
            {fmt(price(product.price))} <i>ج.م</i>
          </b>
          {product.on_sale ? (
            <s>
              <span className="sr-only">السعر قبل الخصم </span>
              {fmt(price(product.regular_price))}
            </s>
          ) : null}
        </div>
      </div>
      <AddToCartButton product={cartProduct(product)} label={product.name} disabled={product.in_stock === false} />
    </article>
  );
}
