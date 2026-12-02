import Link from "next/link";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { blogHref, decodeSlug, fmt } from "@/features/shiitakee/format";
import { ProductCard } from "@/features/shiitakee/ui/ProductCard";
import { ResponsiveImage } from "@/features/shiitakee/ui/ResponsiveImage";
import { SITE_NAME, LOGO_PATH, absoluteUrl, breadcrumbLd, jsonLd, pageMetadata } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

export const revalidate = 3600;
export const dynamicParams = true;

/** Paths render on first visit and are then cached (ISR); the blog tag refreshes them. */
export async function generateStaticParams() {
  return [];
}

type Props = { params: Promise<{ slug: string }> };

const dateFormat = new Intl.DateTimeFormat("ar-EG-u-nu-latn", { year: "numeric", month: "long", day: "numeric" });

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const slug = decodeSlug((await params).slug);
  const post = await storefrontApi.post(slug);
  if (!post) return { title: "المقال مش موجود" };
  const og = post.cover ? post.cover.renditions["1024"] ?? post.cover.src : undefined;
  return pageMetadata({
    title: post.seo_title || post.title,
    description: post.seo_description || post.excerpt,
    path: blogHref(slug),
    image: og,
    imageAlt: post.title,
    type: "article",
    openGraph: { publishedTime: post.published_at ?? undefined, modifiedTime: post.updated_at },
  });
}

export default async function PostPage({ params }: Props) {
  const slug = decodeSlug((await params).slug);
  const post = await storefrontApi.post(slug);
  if (!post) notFound();

  const crumbs = [
    { name: SITE_NAME, path: "/" },
    { name: "المدونة", path: "/blog" },
    { name: post.title, path: blogHref(slug) },
  ];
  const articleLd = {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: post.title,
    description: post.excerpt || undefined,
    image: post.cover ? [absoluteUrl(post.cover.renditions["1024"] ?? post.cover.src)] : undefined,
    datePublished: post.published_at ?? undefined,
    dateModified: post.updated_at,
    mainEntityOfPage: absoluteUrl(blogHref(slug)),
    author: { "@type": "Organization", name: SITE_NAME, url: absoluteUrl("/") },
    publisher: { "@type": "Organization", name: SITE_NAME, logo: { "@type": "ImageObject", url: absoluteUrl(LOGO_PATH) } },
  };

  return (
    <article className="article">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd([articleLd, breadcrumbLd(crumbs)]) }} />
      <header className="phead">
        <div className="wrap phead-in phead-in--narrow">
          <nav className="crumbs crumbs--dark" aria-label="مسار التصفح">
            <ol>
              <li>
                <Link href="/">الرئيسية</Link>
              </li>
              <li>
                <Link href="/blog">المدونة</Link>
              </li>
            </ol>
          </nav>
          {post.category ? <p className="eyebrow">{post.category.name}</p> : null}
          <h1>{post.title}</h1>
          <p>
            {post.published_at ? <time dateTime={post.published_at}>{dateFormat.format(new Date(post.published_at))}</time> : null}
            {" · "}
            {fmt(post.reading_minutes)} دقايق قراءة
          </p>
        </div>
      </header>
      <div className="wrap article-body">
        {post.cover ? (
          <ResponsiveImage image={post.cover} sizes="(max-width: 760px) 100vw, 720px" alt="" className="article-cover" priority />
        ) : null}
        {post.excerpt ? <p className="article-lead">{post.excerpt}</p> : null}
        {/* Sanitised by Django on save (Post.save → sanitize). */}
        <div className="prose" dangerouslySetInnerHTML={{ __html: post.body ?? "" }} />
        {post.gallery.length ? (
          <div className="article-gallery">
            {post.gallery.map((item) => (
              <figure key={item.image.src}>
                <ResponsiveImage image={item.image} sizes="(max-width: 760px) 100vw, 360px" alt={item.caption || item.image.alt} />
                {item.caption ? <figcaption>{item.caption}</figcaption> : null}
              </figure>
            ))}
          </div>
        ) : null}
      </div>
      {post.related_products.length ? (
        <section className="wrap sec sec--tight" aria-labelledby="post-rel-h">
          <div className="sec-head">
            <h2 id="post-rel-h">منتجات في المقال</h2>
          </div>
          <div className="rail">
            {post.related_products.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
        </section>
      ) : null}
    </article>
  );
}
