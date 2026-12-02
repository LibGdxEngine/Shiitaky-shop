from io import StringIO
from unittest import mock

import httpx
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from product.store import views
from product.store.tests.factories import ClearCacheMixin, make_category, make_product
from product.store.tests.utils import NoEnqueueMixin

BASE = '/api/product/store'


class HomeTabsOrderTests(NoEnqueueMixin, ClearCacheMixin, TestCase):
    """
    The shop tabs follow the seeded tab order (best, offers, then six categories), not one tab per
    home category.
    """

    def setUp(self):
        super().setUp()
        # Seeded tab categories (source ids from fixtures/home_seed.json) plus extra home categories.
        seeded = [(110, 'عسل طبيعي'), (65, 'مكملات غذائية'), (73, 'ماتشا يابانية'), (79, 'مقطرات'),
                  (95, 'زيوت خام'), (176, 'مكسرات')]
        self.seeded = []
        for order, (source_id, name) in enumerate(reversed(seeded)):
            category = make_category(name, source_id=source_id, show_on_home=True, home_order=order)
            make_product(f'منتج {name}', categories=[category], is_bestseller=True)
            self.seeded.insert(0, category)
        for index in range(5):
            make_category(f'قسم إضافي {index}', show_on_home=True, home_order=100 + index)

    def test_eight_tabs_in_seed_order_with_short_labels(self):
        data = self.client.get(f'{BASE}/home/').json()
        self.assertEqual(len(data['categories']), 11)
        self.assertEqual(len(data['tabs']), 8)
        self.assertEqual([tab['key'] for tab in data['tabs'][:2]], ['best', 'offers'])
        self.assertEqual([tab['key'] for tab in data['tabs'][2:]], [c.slug for c in self.seeded])
        self.assertEqual(
            [tab['label'] for tab in data['tabs'][2:]], ['عسل', 'مكملات', 'ماتشا', 'مقطرات', 'زيوت', 'مكسرات'],
        )
        # The honey offer still comes from the honey category.
        self.assertEqual(data['honey'][0]['name'], 'منتج عسل طبيعي')

    def test_cards_carry_the_primary_category_name(self):
        data = self.client.get(f'{BASE}/home/').json()
        best = data['tabs'][0]['products']
        self.assertTrue(best)
        self.assertTrue(all(card['category_name'] for card in best))

    def test_without_a_seed_the_first_six_home_categories_are_tabs(self):
        with mock.patch.object(views, 'seeded_category_tabs', return_value=()):
            data = self.client.get(f'{BASE}/home/').json()
        self.assertEqual(len(data['tabs']), 8)
        self.assertEqual(data['tabs'][2]['label'], 'مكسرات')  # home_order 0


class ProductListFilterTests(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def setUp(self):
        super().setUp()
        honey = make_category('عسل')
        self.a = make_product('شاي أخضر', categories=[honey])
        self.b = make_product('عسل سدر', categories=[honey])
        self.hidden = make_product('شاي مخفي', is_active=False)

    def test_ids_filter_skips_unknown_inactive_and_malformed(self):
        ids = ','.join([str(self.a.pk), str(self.hidden.pk), 'not-a-uuid', '00000000-0000-0000-0000-000000000000'])
        data = self.client.get(f'{BASE}/products/', {'ids': ids}).json()
        self.assertEqual([p['id'] for p in data['results']], [str(self.a.pk)])
        self.assertEqual(data['results'][0]['category_name'], 'عسل')

    def test_q_filter_normalises_arabic(self):
        data = self.client.get(f'{BASE}/products/', {'q': 'شاى'}).json()
        self.assertEqual([p['name'] for p in data['results']], ['شاي أخضر'])
        self.assertEqual(self.client.get(f'{BASE}/products/', {'q': 'ش'}).json()['count'], 0)


@override_settings(REVALIDATE_SECRET='s3cret', NEXT_REVALIDATE_URL='http://next/api/revalidate')
class RevalidateStorefrontCommandTests(TestCase):
    @mock.patch('product.store.management.commands.revalidate_storefront.httpx.post')
    def test_all_posts_all_then_every_tag(self, post):
        post.return_value = httpx.Response(200)
        out = StringIO()
        call_command('revalidate_storefront', '--all', stdout=out)
        payloads = [call.kwargs['json'] for call in post.call_args_list]
        self.assertEqual(payloads, [{'all': True}, {'tags': ['catalog', 'blog', 'geo']}])
        self.assertEqual(post.call_args.kwargs['headers'], {'x-revalidate-secret': 's3cret'})
        self.assertEqual(post.call_args.args[0], 'http://next/api/revalidate')

    @mock.patch('product.store.management.commands.revalidate_storefront.httpx.post')
    def test_named_tags_only(self, post):
        post.return_value = httpx.Response(200)
        call_command('revalidate_storefront', 'geo', 'blog', stdout=StringIO())
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs['json'], {'tags': ['blog', 'geo']})

    @mock.patch('product.store.management.commands.revalidate_storefront.httpx.post')
    def test_failures_exit_non_zero(self, post):
        post.return_value = httpx.Response(401)
        with self.assertRaises(CommandError):
            call_command('revalidate_storefront', '--all', stdout=StringIO())
        post.side_effect = httpx.ConnectError('down')
        with self.assertRaises(CommandError):
            call_command('revalidate_storefront', 'catalog', stdout=StringIO())
        with self.assertRaises(CommandError):
            call_command('revalidate_storefront', stdout=StringIO())

    @override_settings(REVALIDATE_SECRET='')
    def test_missing_secret_is_an_error(self):
        with self.assertRaises(CommandError):
            call_command('revalidate_storefront', '--all', stdout=StringIO())
