import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ProductView } from "@/features/shiitakee/product/ProductView";
import { categoryHref, decodeSlug, productHref } from "@/features/shiitakee/format";
import { SITE_NAME, absoluteUrl, breadcrumbLd, jsonLd, pageMetadata } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

/** ISR: tag revalidation (`product:<slug>`, `catalog`) refreshes it on admin saves. */
export const revalidate = 3600;
export const dynamicParams = true;

export async function generateStaticParams() {
  try {
    const { products } = await storefrontApi.productSlugs();
    return products.map((p) => ({ slug: p.slug ?? "" })).filter((p) => p.slug);
  } catch {
    return [];
  }
}

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const slug = decodeSlug((await params).slug);
  const product = await storefrontApi.product(slug);
  if (!product) return { title: "المنتج مش موجود" };
  const image = product.images[0] ?? product.thumb;
  const og = image ? image.renditions["1024"] ?? image.src : undefined;
  const meta = pageMetadata({
    title: product.seo_title || product.name,
    description: product.seo_description || product.short_description,
    path: productHref(slug),
    image: og,
    imageAlt: product.name,
  });
  return {
    ...meta,
    other: {
      "product:price:amount": product.price,
      "product:price:currency": "EGP",
      "product:availability": product.in_stock === false ? "out of stock" : "in stock",
    },
  };
}

export default async function ProductPage({ params }: Props) {
  const slug = decodeSlug((await params).slug);
  const [product, reviews] = await Promise.all([
    storefrontApi.product(slug),
    storefrontApi.reviews(slug).catch(() => ({ count: 0, results: [] })),
  ]);
  if (!product) notFound();

  const url = absoluteUrl(productHref(slug));
  const average = Number(product.rating.average);
  const category = product.categories?.[0];
  const crumbs = [
    { name: SITE_NAME, path: "/" },
    category ? { name: category.name, path: categoryHref(category.slug ?? "") } : { name: "المتجر", path: "/shop" },
    { name: product.name, path: productHref(slug) },
  ];
  const images = product.images.length ? product.images : product.thumb ? [product.thumb] : [];
  const productLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.name,
    url,
    image: images.map((image) => absoluteUrl(image.renditions["1024"] ?? image.src)),
    brand: { "@type": "Brand", name: SITE_NAME },
    sku: product.sku || undefined,
    description: product.short_description || undefined,
    offers: {
      "@type": "Offer",
      url,
      price: product.price,
      priceCurrency: "EGP",
      availability: product.in_stock === false ? "https://schema.org/OutOfStock" : "https://schema.org/InStock",
    },
    ...(product.rating.count > 0
      ? {
          aggregateRating: { "@type": "AggregateRating", ratingValue: average.toFixed(1), reviewCount: product.rating.count },
          ...(reviews.results.length
            ? {
                review: reviews.results.slice(0, 5).map((review) => ({
                  "@type": "Review",
                  author: { "@type": "Person", name: review.name },
                  reviewRating: { "@type": "Rating", ratingValue: review.rating, bestRating: 5 },
                  reviewBody: review.body,
                  datePublished: review.created_at,
                })),
              }
            : {}),
        }
      : {}),
  };

  return (
    <>
      <script
        type="application/ld+json"
        // JSON-LD per the Next guide: `<` is escaped so the payload cannot close the script tag.
        dangerouslySetInnerHTML={{ __html: jsonLd([productLd, breadcrumbLd(crumbs)]) }}
      />
      <ProductView product={product} reviews={reviews.results} url={url} />
    </>
  );
}
