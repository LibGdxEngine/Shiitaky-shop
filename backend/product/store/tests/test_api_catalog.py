from decimal import Decimal
from urllib.parse import quote

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from product.blog.models import Post
from product.store.models import StoreSettings
from product.store.tests.factories import ClearCacheMixin, add_image, make_category, make_product
from product.store.tests.utils import NoEnqueueMixin

BASE = '/api/product/store'


class HomeApiTests(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def setUp(self):
        super().setUp()
        StoreSettings.objects.create(whatsapp_number='201000000000', shipping_note='الشحن خلال 3 أيام')
        self.honey = make_category('عسل طبيعي', show_on_home=True, home_order=0)
        self.tea = make_category('شاي وأعشاب', show_on_home=True, home_order=1)
        self.hidden = make_category('مخفي', show_on_home=True, is_active=False)
        for index in range(10):
            product = make_product(
                f'عسل {index}', categories=[self.honey], is_bestseller=index < 3,
                sale='50.00' if index % 2 else None, is_featured=index < 6, featured_order=10 - index,
            )
            add_image(product)
        for index in range(4):
            make_product(f'شاي {index}', categories=[self.tea])
        for index in range(4):
            Post.objects.create(title=f'مقال {index}', status=Post.Status.PUBLISHED, published_at=timezone.now())
        Post.objects.create(title='مسودة', status=Post.Status.DRAFT)

    def test_home_payload_shape_and_query_budget(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(f'{BASE}/home/')
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(queries), 8)

        data = response.json()
        self.assertEqual(len(data['hero']), 5)
        # Ordered by featured_order: the highest index among the featured six comes first.
        self.assertEqual(data['hero'][0]['name'], 'عسل 5')
        self.assertEqual([c['slug'] for c in data['categories']], [self.honey.slug, self.tea.slug])
        tabs = {tab['key']: tab for tab in data['tabs']}
        self.assertEqual(len(tabs['best']['products']), 3)
        self.assertTrue(all(p['on_sale'] for p in tabs['offers']['products']))
        self.assertEqual(len(tabs[self.honey.slug]['products']), 8)
        self.assertEqual(len(tabs[self.tea.slug]['products']), 4)
        self.assertEqual(len(data['honey']), 4)
        self.assertEqual(len(data['posts']), 3)
        self.assertEqual(data['settings'], {'whatsapp_number': '201000000000', 'shipping_note': 'الشحن خلال 3 أيام'})
        thumb = tabs[self.honey.slug]['products'][0]['thumb']
        self.assertEqual(thumb['renditions']['320'], '/media/products/src/r/abc-320.webp')


class CatalogApiTests(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.parent = make_category('منتجات طبيعية')
        self.honey = make_category('عسل', parent=self.parent)
        self.inactive_category = make_category('Make-up', is_active=False)
        self.sidr = make_product(
            'عسل سدر جبلي', regular='350.00', categories=[self.honey], source_url='https://shiitakee.com/x',
            sku='HNY-1',
        )
        self.cheap = make_product('عسل زهور', regular='90.00', sale='70.00', categories=[self.honey])
        self.hidden = make_product('منتج مخفي', is_active=False, categories=[self.honey])

    def test_encoded_arabic_slug_returns_detail(self):
        response = self.client.get(f'{BASE}/products/{quote(self.sidr.slug)}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['name'], 'عسل سدر جبلي')
        self.assertEqual([c['slug'] for c in data['breadcrumb']], [self.parent.slug, self.honey.slug])
        self.assertEqual(data['rating']['distribution'], {'5': 0, '4': 0, '3': 0, '2': 0, '1': 0})
        self.assertNotIn('source_url', data)
        self.assertNotIn('shiitakee.com', response.content.decode())

    def test_inactive_and_unknown_products_are_404_envelopes(self):
        for slug in (self.hidden.slug, 'لا-يوجد'):
            response = self.client.get(f'{BASE}/products/{quote(slug)}/')
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()['error']['code'], 'not_found')

    def test_product_list_filters_ordering_and_page_size(self):
        for index in range(30):
            make_product(f'منتج {index:02d}', regular='10.00')
        response = self.client.get(f'{BASE}/products/')
        self.assertEqual(response.json()['count'], 32)
        self.assertEqual(len(response.json()['results']), 24)
        self.assertEqual(len(self.client.get(f'{BASE}/products/?page=2').json()['results']), 8)

        by_category = self.client.get(f'{BASE}/products/', {'category': self.honey.slug, 'ordering': '-price'}).json()
        self.assertEqual([p['slug'] for p in by_category['results']], [self.sidr.slug, self.cheap.slug])
        on_sale = self.client.get(f'{BASE}/products/', {'on_sale': 'true'}).json()
        self.assertEqual([p['slug'] for p in on_sale['results']], [self.cheap.slug])
        self.assertEqual(on_sale['results'][0]['discount_percent'], 22)

    def test_categories_are_active_only_with_counts(self):
        data = self.client.get(f'{BASE}/categories/').json()
        counts = {c['slug']: c['product_count'] for c in data}
        self.assertNotIn(self.inactive_category.slug, counts)
        self.assertEqual(counts[self.honey.slug], 2)
        self.assertEqual(self.client.get(f'{BASE}/categories/{quote(self.honey.slug)}/').status_code, 200)
        response = self.client.get(f'{BASE}/categories/{quote(self.inactive_category.slug)}/')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['error']['code'], 'not_found')

    def test_slugs_list_active_products_and_categories(self):
        data = self.client.get(f'{BASE}/products/slugs/').json()
        slugs = {row['slug'] for row in data['products']}
        self.assertEqual(slugs, {self.sidr.slug, self.cheap.slug})
        # The image sitemap reads each product's main image; products without one send null.
        self.assertTrue(all('image' in row for row in data['products']))
        self.assertNotIn(self.inactive_category.slug, {row['slug'] for row in data['categories']})

    def test_settings_and_countries(self):
        settings = self.client.get(f'{BASE}/settings/').json()
        self.assertEqual(settings['whatsapp_number'], '201026269640')
        countries = self.client.get(f'{BASE}/countries/').json()
        self.assertEqual([c['iso2'] for c in countries], ['EG'])
        self.assertEqual(len(countries[0]['cities']), 27)
        self.assertEqual(countries[0]['mobile_pattern'], r'^01[0125]\d{8}$')

    def test_tagged_endpoints_are_not_cached_by_django(self):
        urls = [
            f'{BASE}/home/', f'{BASE}/settings/', f'{BASE}/countries/', f'{BASE}/categories/',
            f'{BASE}/categories/{quote(self.honey.slug)}/', f'{BASE}/products/', f'{BASE}/products/slugs/',
            f'{BASE}/products/{quote(self.sidr.slug)}/', f'{BASE}/products/{quote(self.sidr.slug)}/reviews/',
            '/api/product/blog/posts/', '/api/product/blog/categories/',
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn('max-age', response.get('Cache-Control', ''))
                self.assertNotIn('Cookie', response.get('Vary', ''))

        # An admin change is visible on the very next request.
        self.sidr.regular_price = Decimal('400.00')
        self.sidr.save()
        data = self.client.get(f'{BASE}/products/{quote(self.sidr.slug)}/').json()
        self.assertEqual(data['price'], '400.00')


class RelatedProductsTests(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def test_admin_picks_then_category_then_featured_filler(self):
        category = make_category('مكملات')
        other = make_category('أخرى')
        product = make_product('أساسي', categories=[category])
        pick_b = make_product('ب اختيار', categories=[other])
        pick_a = make_product('أ اختيار', categories=[other], is_bestseller=True)
        pick_out = make_product('نفد', categories=[other], in_stock=False)
        product.related_products.set([pick_b, pick_a, pick_out])
        same_plain = make_product('ج نفس القسم', categories=[category])
        same_sale = make_product('د نفس القسم', categories=[category], sale='50.00')
        same_best = make_product('ه نفس القسم', categories=[category], is_bestseller=True)
        make_product('غير نشط', categories=[category], is_active=False)
        featured = make_product('مميز', categories=[other], is_featured=True)
        bestseller = make_product('الأكثر', categories=[other], is_bestseller=True)
        for index in range(5):
            make_product(f'عادي {index}', categories=[other])

        data = self.client.get(f'{BASE}/products/{quote(product.slug)}/').json()
        self.assertEqual([p['slug'] for p in data['related']], [
            pick_a.slug, pick_b.slug,                       # admin picks: bestseller first, then name
            same_best.slug, same_sale.slug, same_plain.slug,  # same category: bestseller, on sale, name
            featured.slug, bestseller.slug,                  # filler: featured, then bestseller
        ])

    def test_related_stops_at_eight(self):
        category = make_category('قسم')
        product = make_product('أساسي', categories=[category])
        for index in range(12):
            make_product(f'منتج {index:02d}', categories=[category])
        data = self.client.get(f'{BASE}/products/{quote(product.slug)}/').json()
        self.assertEqual(len(data['related']), 8)
        self.assertNotIn(product.slug, [p['slug'] for p in data['related']])
