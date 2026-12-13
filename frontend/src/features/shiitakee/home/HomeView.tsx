import Link from "next/link";
import Image from "next/image";
import { STORE_ADDRESS, STORE_GEO, STORE_PHONE } from "../contact";
import { blogHref, categoryHref, fmt, localPhone } from "../format";
import type { CatalogStats, Home, HomePost, ProductCardData, StoreCategory } from "../types";
import { ArrowIcon, ChevronIcon } from "../ui/icons";
import { ProductCard } from "../ui/ProductCard";
import { ResponsiveImage } from "../ui/ResponsiveImage";
import { GoalPicker } from "./GoalPicker";
import { HeroCarousel } from "./HeroCarousel";
import { ShopTabs } from "./ShopTabs";
import { TabLink } from "./TabLink";

const delay = (ms: number) => ({ "--d": `${ms}ms` }) as React.CSSProperties;
const isHoney = (name: string) => name.includes("عسل");

function Hero({ home, stats }: { home: Home; stats: CatalogStats }) {
  return (
    <header className="hero">
      <div className="wrap hero-in">
        <div className="hero-copy">
          <p className="eyebrow rise">علامة مصرية من 2018 · من الطبيعة لبيتك</p>
          {/* The headline is an LCP candidate: it paints at once, only the supporting lines rise. */}
          <h1>
            مكملات صحية طبيعية،
            <br />
            <em>لكل احتياج.</em>
          </h1>
          <p className="hero-lead rise" style={delay(40)}>
            تركيبات ومكملات طبيعية مجهّزة لاحتياجك: الهضم والقولون، تنظيم السكر، الضغط، المناعة والطاقة. ومعاها
            عسل وأعشاب وزيوت خام. بتوصلك لحد باب البيت، وتدفع عند الاستلام.
          </p>
          <div className="hero-cta rise" style={delay(80)}>
            <TabLink className="btn btn--lime" tab="best">
              <span>تسوّق المنتجات</span>
              <ArrowIcon />
            </TabLink>
            <TabLink className="btn btn--ghost" tab="offers">
              شوف العروض
            </TabLink>
          </div>
          <div className="hero-stats rise" style={delay(120)}>
            <div>
              <b>{fmt(stats.products)}</b>
              <span>منتج طبيعي</span>
            </div>
            <div>
              <b>{fmt(home.categories.length)}</b>
              <span>قسم</span>
            </div>
            <div>
              <b>{fmt(stats.offers)}</b>
              <span>منتج عليه خصم</span>
            </div>
          </div>
        </div>
        <HeroCarousel products={home.hero} />
      </div>
    </header>
  );
}

const trustIcon = {
  "aria-hidden": true,
  width: 22,
  height: 22,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.7,
  strokeLinecap: "round",
  strokeLinejoin: "round",
} as const;

function TrustStrip() {
  return (
    <div className="trust wrap rise" style={delay(160)}>
      <div className="trust-in">
        <div className="trust-item">
          <span className="trust-ico">
            <svg {...trustIcon}>
              <rect x="3" y="6" width="18" height="12" rx="2" />
              <circle cx="12" cy="12" r="2.6" />
              <path d="M6.5 9.5v5M17.5 9.5v5" />
            </svg>
          </span>
          <div>
            <b>الدفع عند الاستلام</b>
            <span>ادفع لما طلبك يوصلك</span>
          </div>
        </div>
        <div className="trust-item">
          <span className="trust-ico">
            <svg {...trustIcon}>
              <path d="M10 6h11v10H10zM10 9H6l-3 3.5V16h7" />
              <circle cx="7" cy="17.5" r="1.8" />
              <circle cx="17" cy="17.5" r="1.8" />
            </svg>
          </span>
          <div>
            <b>توصيل لكل محافظات مصر</b>
            <span>لحد باب البيت</span>
          </div>
        </div>
        <div className="trust-item">
          <span className="trust-ico">
            <svg {...trustIcon}>
              <path d="M4 5h16v11H9l-5 4z" />
              <path d="M8.5 9.5h7M8.5 12.5h4" />
            </svg>
          </span>
          <div>
            <b>اسألنا قبل ما تطلب</b>
            <span>على واتساب وماسنجر</span>
          </div>
        </div>
        <div className="trust-item">
          <span className="trust-ico">
            <svg {...trustIcon}>
              <path d="M12 21c0-6 0-9 0-12" />
              <path d="M12 13c-4.5 0-7-2.5-7-7 4.5 0 7 2.5 7 7z" />
              <path d="M12 10c0-3.6 2-6 6-6 0 3.6-2 6-6 6z" />
            </svg>
          </span>
          <div>
            <b>علامة مصرية من 2018</b>
            <span>بازارات ومعارض ومؤتمرات</span>
          </div>
        </div>
      </div>
    </div>
  );
}

function Categories({ categories }: { categories: StoreCategory[] }) {
  if (!categories.length) return null;
  return (
    <section id="categories" className="sec wrap">
      <div className="sec-head reveal">
        <h2>تسوّق حسب القسم</h2>
        <p>{fmt(categories.length)} قسم، أولها المكملات الصحية ومشروبات المناعة، وبعدها العسل والأعشاب والزيوت.</p>
      </div>
      <div className="cats" data-stagger="">
        {categories.map((c) => (
          <a key={c.id} className="cat" href={categoryHref(c.slug)}>
            <ResponsiveImage image={c.image} sizes="68px" alt="" />
            <span className="cat-txt">
              <b>{c.name}</b>
              <span>
                <span className="num">{fmt(c.product_count)}</span> منتج
              </span>
            </span>
            <ChevronIcon />
          </a>
        ))}
      </div>
    </section>
  );
}

function Shop({ home }: { home: Home }) {
  const tabs = home.tabs.filter((t) => t.products.length);
  if (!tabs.length) return null;
  return (
    <section id="shop" className="sec wrap">
      <div className="sec-head reveal">
        <h2>مختارات من المتجر</h2>
        <a className="more lnk" href="#categories">
          <span>كل الأقسام</span>
          <ArrowIcon size={16} />
        </a>
      </div>
      <ShopTabs
        tabs={tabs.map(({ key, label, category }) => ({ key, label, category }))}
        firstPanel={tabs[0].products.map((p) => (
          <ProductCard key={`${tabs[0].key}-${p.id}`} product={p} category={tabs[0].category?.name} />
        ))}
      />
    </section>
  );
}

function HoneyOffer({ home }: { home: Home }) {
  const jars: ProductCardData[] = home.honey.slice(0, 4);
  if (!jars.length) return null;
  const honey = home.categories.find((c) => isHoney(c.name));
  const honeyTab = home.tabs.find((t) => t.category && isHoney(t.category.name));
  return (
    <section className="offer wrap" aria-labelledby="offer-h">
      <div className="offer-in reveal">
        <div className="offer-txt">
          <p className="eyebrow">عروض افتتاح الفرع الجديد</p>
          <h2 className="h2" id="offer-h">
            اختاري 3 أنواع عسل، والرابع هدية.
          </h2>
          <p>
            سدر جبلي، زعتر ليبي، كمون أسود، أعشاب جبلية وغيرها.
            {honey ? ` ${fmt(honey.product_count)} نوع عسل طبيعي تختاري منهم.` : null}
          </p>
          <TabLink className="btn btn--lime" tab={honeyTab?.key ?? "best"} style={{ marginTop: 6 }}>
            <span>شوفي أنواع العسل</span>
            <ArrowIcon />
          </TabLink>
        </div>
        {/* Three jars arrive, a beat, then the fourth and its gift tag: the offer explains itself. */}
        <div className="jars" aria-hidden="true">
          {jars.map((p, i) => (
            <div key={p.id} className="jar">
              <ResponsiveImage image={p.thumb} sizes="148px" alt="" />
              {i === jars.length - 1 && <span className="jar-gift">هدية</span>}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function Consult({ whatsapp }: { whatsapp: string }) {
  return (
    <section id="consult" className="consult">
      <div className="wrap consult-in">
        <div className="stack reveal">
          <p className="kicker">خدمة الاستشارات</p>
          <h2 className="h2">مش عارف تختار؟ قولّنا هدفك، ونرشّحلك اللي يناسبك.</h2>
          <p style={{ maxWidth: 500, color: "var(--ink-2)", fontSize: 17 }}>
            استشارات تغذية وصحة على واتساب وماسنجر، وكمان في الفرع. وتقدر تسألنا عن أي منتج قبل ما تطلب.
          </p>
          <GoalPicker whatsapp={whatsapp} />
        </div>
        <ol className="steps reveal">
          <li>
            <span className="num">1</span>
            <div>
              <strong>تبعتلنا طلبك</strong>
              <span>اكتب إنك عايز نصايح غذائية، على واتساب أو ماسنجر.</span>
            </div>
          </li>
          <li>
            <span className="num">2</span>
            <div>
              <strong>نسألك عن هدفك</strong>
              <span>تخسيس، نشاط، ولا صحة عامة.</span>
            </div>
          </li>
          <li>
            <span className="num">3</span>
            <div>
              <strong>نعرف اللي ما بتحبوش</strong>
              <span>الأكلات اللي عايز تتجنبها أو مش بتحبها.</span>
            </div>
          </li>
          <li>
            <span className="num">4</span>
            <div>
              <strong>خطة مبدئية ومتابعة</strong>
              <span>خطة غذائية متوازنة مبدئية، وبعدها متابعة ورد على أسئلتك.</span>
            </div>
          </li>
        </ol>
      </div>
    </section>
  );
}

function Story() {
  return (
    <section id="story" className="story">
      <div className="wrap story-in">
        <div className="portrait reveal">
          <Image
            src="/shiitakee/img/brand/founder.webp"
            alt="د. فاطمة جمال، المؤسس والمدير التنفيذي لشيتاكي، في إحدى الفعاليات"
            width={760}
            height={950}
            sizes="(max-width: 440px) 100vw, 380px"
            unoptimized
          />
        </div>
        <div className="stack reveal" style={{ gap: 20 }}>
          <p className="eyebrow">رسالة المؤسس</p>
          <h2 className="h2">بدأنا في 2018 من البازارات، وسمعنا الناس الأول.</h2>
          <p className="story-p">
            شيتاكي بدأت بخطوات بسيطة: بحث مستمر، ووجود مباشر مع العملاء في البازارات والفعاليات والمؤتمرات. واتعلمنا إن
            النجاح مش بمنتج كويس بس، لكن ببناء الثقة وتقديم المعرفة والالتزام بخدمة العميل.
          </p>
          <blockquote className="quote">
            <p>«مرحباً بكم في شيتاكي... حيث تبدأ رحلة الصحة بثقة»</p>
            <footer>د. فاطمة جمال، المؤسس والمدير التنفيذي · 16 ألف متابع على فيسبوك</footer>
          </blockquote>
          <div className="values">
            <span>الجودة</span>
            <span>الثقة</span>
            <span>الشفافية</span>
            <span>الابتكار</span>
            <span>الالتزام</span>
          </div>
        </div>
      </div>
    </section>
  );
}

function Branch({ whatsapp }: { whatsapp: string }) {
  return (
    <section id="branch" className="wrap branch">
      <div className="stack reveal">
        <p className="kicker">الفرع</p>
        <h2 className="h2">زورنا في العبور</h2>
        <p style={{ fontSize: 17, color: "var(--ink-2)" }}>
          {STORE_ADDRESS}
          <br />
          <span className="todo" style={{ fontSize: "inherit" }}>
            [مواعيد العمل]
          </span>
        </p>
        <p className="branch-offer">
          <strong>عروض افتتاح الفرع الجديد:</strong> اختاري 3 أنواع عسل والرابع هدية.
        </p>
        <div className="contacts">
          {whatsapp ? (
            <a className="lnk" href={`https://wa.me/${whatsapp}`}>
              واتساب: <strong dir="ltr">{localPhone(whatsapp)}</strong>
            </a>
          ) : null}
          <a className="lnk" href={`tel:+${STORE_PHONE}`}>
            اتصال: <strong dir="ltr">{localPhone(STORE_PHONE)}</strong>
          </a>
        </div>
        <a
          className="btn btn--outline"
          href={`https://maps.google.com/?q=${STORE_GEO.latitude},${STORE_GEO.longitude}`}
          style={{ alignSelf: "flex-start" }}
        >
          افتح على الخريطة
        </a>
      </div>
      <div className="map reveal">
        <iframe
          title="خريطة موقع فرع شيتاكي في العبور"
          loading="lazy"
          referrerPolicy="no-referrer"
          src={`https://maps.google.com/maps?q=${STORE_GEO.latitude},${STORE_GEO.longitude}&z=15&hl=ar&output=embed`}
        />
      </div>
    </section>
  );
}

function BlogTeaser({ posts }: { posts: HomePost[] }) {
  if (!posts.length) return null;
  return (
    <section id="blog" className="sec wrap">
      <div className="sec-head reveal">
        <h2>من المدونة</h2>
        <Link className="more lnk" href="/blog">
          <span>كل المقالات</span>
          <ArrowIcon size={16} />
        </Link>
      </div>
      <div className="posts" data-stagger="">
        {posts.map((post) => (
          <article key={post.id} className="post">
            <span className="post-media">
              <ResponsiveImage image={post.cover} sizes="(max-width: 700px) 92vw, 380px" alt="" />
            </span>
            <h3>
              <a href={blogHref(post.slug)}>{post.title}</a>
            </h3>
            {post.excerpt ? <p>{post.excerpt}</p> : null}
          </article>
        ))}
      </div>
    </section>
  );
}

/** The storefront landing page, rendered on the server from Django's `home/` payload. */
export function HomeView({ home, stats }: { home: Home; stats: CatalogStats }) {
  const whatsapp = home.settings.whatsapp_number;
  return (
    <>
      <Hero home={home} stats={stats} />
      <TrustStrip />
      <Categories categories={home.categories} />
      <Consult whatsapp={whatsapp} />
      <Shop home={home} />
      <HoneyOffer home={home} />
      <Story />
      <Branch whatsapp={whatsapp} />
      <BlogTeaser posts={home.posts} />
    </>
  );
}
