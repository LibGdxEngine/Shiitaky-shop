import type { Metadata } from "next";
import { PageHead } from "@/features/shiitakee/catalog/PageHead";
import { blogHref, fmt } from "@/features/shiitakee/format";
import { ResponsiveImage } from "@/features/shiitakee/ui/ResponsiveImage";
import { pageMetadata } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

export const revalidate = 3600;

export const metadata: Metadata = pageMetadata({
  title: "المدونة",
  description: "مقالات شيتاكي عن العسل والأعشاب والمكملات والتغذية الصحية.",
  path: "/blog",
});

const dateFormat = new Intl.DateTimeFormat("ar-EG-u-nu-latn", { year: "numeric", month: "long", day: "numeric" });

/** Published posts from the Django admin, newest first (ISR, tag `blog`). */
export default async function BlogPage() {
  const page = await storefrontApi.posts();
  return (
    <>
      <PageHead title="المدونة" lead="نصايح ومعلومات عن الصحة من الطبيعة." />
      <div className="wrap sec sec--page">
        {page.results.length ? (
          <div className="posts posts--page">
            {page.results.map((post) => (
              <article key={post.id} className="post">
                <ResponsiveImage image={post.cover} sizes="(max-width: 700px) 92vw, 380px" alt="" />
                {post.category ? <span className="card-cat">{post.category.name}</span> : null}
                <h2 className="post-title">
                  <a href={blogHref(post.slug ?? "")}>{post.title}</a>
                </h2>
                {post.excerpt ? <p>{post.excerpt}</p> : null}
                <p className="post-meta">
                  {post.published_at ? <time dateTime={post.published_at}>{dateFormat.format(new Date(post.published_at))}</time> : null}
                  <span>· {fmt(post.reading_minutes)} دقايق قراءة</span>
                </p>
              </article>
            ))}
          </div>
        ) : (
          <div className="empty panel">
            <p>لسه مفيش مقالات منشورة.</p>
          </div>
        )}
      </div>
    </>
  );
}
