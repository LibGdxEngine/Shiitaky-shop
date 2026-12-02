from django.test import TestCase

from product.store.tests.factories import ClearCacheMixin, add_image, make_category, make_product
from product.store.tests.utils import NoEnqueueMixin

SEARCH = '/api/product/store/products/search/'


class SearchApiTests(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def setUp(self):
        super().setUp()
        herbs = make_category('أعشاب')
        self.tea = make_product('شاي أخضر', categories=[herbs])
        add_image(self.tea)
        self.honey_name = make_product('عسل سدر')
        self.honey_desc = make_product('ملعقة خشب', short_description='مناسبة لتقليب العسل')
        self.matcha = make_product('Matcha Latte', sku='MTC-200')
        self.hidden = make_product('عسل مخفي', is_active=False)

    def search(self, q, **extra):
        return self.client.get(SEARCH, {'q': q}, **extra)

    def slugs(self, q):
        return [row['slug'] for row in self.search(q).json()['results']]

    def test_alef_maqsura_and_hamza_variants_match(self):
        self.assertEqual(self.slugs('شاى'), [self.tea.slug])
        self.assertIn(self.tea.slug, self.slugs('اعشاب'))

    def test_name_match_ranks_above_description_match(self):
        self.assertEqual(self.slugs('عسل'), [self.honey_name.slug, self.honey_desc.slug])

    def test_one_character_query_returns_empty(self):
        response = self.search('ع')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'results': []})

    def test_english_name_and_sku_match(self):
        self.assertEqual(self.slugs('mtc-200'), [self.matcha.slug])
        self.assertEqual(self.slugs('MATCHA'), [self.matcha.slug])

    def test_payload_has_thumb_and_no_private_fields(self):
        row = self.search('شاي').json()['results'][0]
        self.assertEqual(set(row), {'id', 'slug', 'name', 'price', 'regular_price', 'on_sale', 'thumb', 'in_stock'})
        self.assertEqual(row['thumb'], '/media/products/src/r/abc-320.webp')

    def test_sixty_first_call_in_a_minute_is_throttled(self):
        for index in range(60):
            self.assertEqual(self.search('عسل').status_code, 200, index)
        response = self.search('عسل')
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()['error']['code'], 'throttled')

    def test_search_is_browser_cacheable_for_a_minute(self):
        self.assertIn('max-age=60', self.search('عسل')['Cache-Control'])
