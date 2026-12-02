import type { Home, ProductCardData, StoreImage } from "../../types";

const image = (name: string): StoreImage => ({
  src: `http://media.test/${name}.webp`,
  width: 800,
  height: 800,
  alt: name,
  renditions: { "320": `http://media.test/${name}-320.webp`, "640": `http://media.test/${name}-640.webp` },
});

const product = (n: number, name: string, extra: Partial<ProductCardData> = {}): ProductCardData => ({
  id: `p-${n}`,
  slug: `منتج-${n}`,
  name,
  price: "100.00",
  regular_price: "100.00",
  on_sale: false,
  discount_percent: 0,
  in_stock: true,
  rating_average: "0.00",
  review_count: 0,
  thumb: image(`p-${n}`),
  category_name: "مكملات غذائية",
  ...extra,
});

const hero = (n: number, name: string, short_description: string) => ({
  ...product(n, name),
  short_description,
  hero_image: image(`hero-${n}`),
});

const honeyCategory = { id: "c-honey", name: "عسل طبيعى", slug: "عسل-طبيعى" };
const nutsCategory = { id: "c-nuts", name: "المكسرات", slug: "المكسرات" };

const honey = [
  product(11, "عسل زهرة البردقوش 500جم"),
  product(12, "عسل زهرة البرسيم – 1000 جم"),
  product(13, "عسل زهرة الشمر 500 gm"),
  product(14, "عسل زهرة اليانسون-500جم"),
];

/** A trimmed `GET /api/product/store/home/` payload, shaped by the generated `Home` schema. */
export const homeFixture: Home = {
  hero: [
    hero(1, "الشيلاجيت -سائل-30مل", "مستخلص طبيعي غني بالمعادن والفيتامينات. يستخدم من آلاف السنين."),
    hero(2, "عسل سدر جبلي بري-من قلب وديان-500جم", "عسل خام من زهور شجرة السدر البري."),
    { ...hero(3, "طحلب اسبيرولينا بودر30جم", ""), on_sale: true, discount_percent: 7, price: "695.00", regular_price: "750.00" },
  ],
  categories: [
    { id: "c-honey", name: "عسل طبيعى", slug: "عسل-طبيعى", image: image("c-honey"), product_count: 21 },
    { id: "c-nuts", name: "المكسرات", slug: "المكسرات", image: image("c-nuts"), product_count: 18 },
  ],
  tabs: [
    { key: "best", label: "الأكثر مبيعاً", category: null, products: [product(21, "الأشواجندا -30تابلت"), product(22, "المورينجا -30تابلت")] },
    {
      key: "offers",
      label: "العروض",
      category: null,
      products: [product(31, "ماتشا لاتيه", { on_sale: true, discount_percent: 25, price: "1500.00", regular_price: "2000.00" })],
    },
    { key: honeyCategory.slug, label: honeyCategory.name, category: honeyCategory, products: honey },
    { key: nutsCategory.slug, label: nutsCategory.name, category: nutsCategory, products: [product(41, "كاجو محمص 250جم"), product(42, "لوز نيء 250جم")] },
  ],
  honey,
  posts: [],
  settings: { whatsapp_number: "201026269640", shipping_note: "" },
};

export const statsFixture = { products: 345, offers: 84 };
