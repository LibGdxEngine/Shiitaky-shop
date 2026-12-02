from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from PIL import Image

from product.store.models import City, Country, ProductImage, StoreSettings
from product.store.models.orders import REFERENCE_ALPHABET, Order
from product.store.search import normalize_ar
from product.store.text import sanitize
from product.store.tests.factories import make_product
from product.store.tests.utils import TempMediaMixin, png_upload


class GeoSeedTests(TestCase):
    def test_egypt_has_27_active_governorates(self):
        egypt = Country.objects.get(iso2='EG')
        self.assertTrue(egypt.is_active)
        self.assertEqual(egypt.dial_code, '+20')
        self.assertEqual(City.objects.filter(country=egypt, is_active=True).count(), 27)
        cairo = City.objects.get(country=egypt, name_en='Cairo')
        self.assertEqual(cairo.name_ar, 'القاهرة')
        self.assertFalse(City.objects.filter(country=egypt, name_en='').exists())

    def test_six_gulf_countries_are_seeded_inactive(self):
        inactive = set(Country.objects.filter(is_active=False).values_list('iso2', flat=True))
        self.assertEqual(inactive, {'SA', 'AE', 'KW', 'QA', 'BH', 'OM'})
        for country in Country.objects.filter(is_active=False):
            self.assertGreaterEqual(country.cities.count(), 3, country.iso2)


class ProductModelTests(TestCase):
    def test_arabic_name_gets_arabic_slug(self):
        product = make_product(name='عسل السدر الجبلي')
        self.assertEqual(product.slug, 'عسل-السدر-الجبلي')

    def test_slug_collision_gets_suffix(self):
        make_product(name='زيت زيتون')
        second = make_product(name='زيت زيتون')
        self.assertEqual(second.slug, 'زيت-زيتون-2')

    def test_sale_lower_than_regular_is_on_sale(self):
        product = make_product(regular='200.00', sale='150.00')
        self.assertTrue(product.on_sale)
        self.assertEqual(product.price, Decimal('150.00'))
        self.assertEqual(product.discount_percent, 25)

    def test_sale_equal_or_above_regular_is_not_on_sale(self):
        for sale in ('200.00', '250.00'):
            with self.subTest(sale=sale):
                product = make_product(name=f'p {sale}', regular='200.00', sale=sale)
                self.assertFalse(product.on_sale)
                self.assertEqual(product.price, Decimal('200.00'))
                self.assertEqual(product.discount_percent, 0)

    def test_price_is_recomputed_on_save(self):
        product = make_product(regular='100.00')
        self.assertEqual(product.price, Decimal('100.00'))
        product.sale_price = Decimal('80.00')
        product.save(update_fields=['sale_price'])
        product.refresh_from_db()
        self.assertTrue(product.on_sale)
        self.assertEqual(product.price, Decimal('80.00'))

    def test_description_is_sanitised_on_save(self):
        product = make_product(description_html='<p>مرحبا</p><script>alert(1)</script>')
        self.assertEqual(product.description_html, '<p>مرحبا</p>')

    def test_search_columns_are_normalised(self):
        product = make_product(name='عَسَل أبيض', sku='SKU-1', tags=['هديّة'])
        self.assertIn('عسل ابيض', product.search_name)
        self.assertIn('sku-1', product.search_name)
        self.assertIn('هديه', product.search_extra)

    def test_category_names_feed_search_extra(self):
        from product.store.models import Category

        product = make_product()
        product.categories.add(Category.objects.create(name='منتجات النحل'))
        product.refresh_from_db()
        self.assertIn('منتجات النحل', product.search_extra)


class ImageRenditionTests(TempMediaMixin, TestCase):
    def test_saved_image_gets_three_webp_renditions(self):
        image = ProductImage.objects.create(product=make_product(), image=png_upload(1500, 1000))
        image.refresh_from_db()
        renditions = image.renditions['renditions']
        self.assertEqual(sorted(renditions, key=int), ['320', '640', '1024'])
        self.assertEqual((image.width, image.height), (1500, 1000))
        self.assertEqual(len(image.checksum), 64)
        for width, name in renditions.items():
            self.assertRegex(name, rf'^products/src/r/[0-9a-f]{{16}}-{width}\.webp$')
            with Image.open(Path(settings.MEDIA_ROOT) / name) as rendered:
                self.assertEqual(rendered.format, 'WEBP')
                self.assertEqual(rendered.width, int(width))

    def test_small_image_is_never_upscaled(self):
        image = ProductImage.objects.create(product=make_product(), image=png_upload(500, 400))
        self.assertEqual(sorted(image.renditions['renditions'], key=int), ['320'])
        tiny = ProductImage.objects.create(product=make_product(name='tiny'), image=png_upload(200, 100))
        self.assertEqual(list(tiny.renditions['renditions']), ['200'])

    def test_identical_uploads_share_rendition_files(self):
        first = ProductImage.objects.create(product=make_product(name='a'), image=png_upload(800, 600))
        second = ProductImage.objects.create(product=make_product(name='b'), image=png_upload(800, 600))
        self.assertEqual(first.renditions['renditions'], second.renditions['renditions'])

    def test_resave_without_change_does_not_rerender(self):
        image = ProductImage.objects.create(product=make_product(), image=png_upload(700, 500))
        before = dict(image.renditions)
        image.alt = 'jar'
        image.save()
        self.assertEqual(image.renditions, before)


class SanitizeTests(TestCase):
    def test_script_is_removed(self):
        self.assertEqual(sanitize('<p>hi</p><script>alert(1)</script>'), '<p>hi</p>')

    def test_shiitakee_links_are_unwrapped(self):
        for href in ('https://shiitakee.com/product/x', 'http://www.shiitakee.com/', 'https://shop.SHIITAKEE.com/a'):
            with self.subTest(href=href):
                html = sanitize(f'<p>اشتري <a href="{href}">من هنا</a> الآن</p>')
                self.assertEqual(html, '<p>اشتري من هنا الآن</p>')

    def test_lookalike_host_is_not_unwrapped(self):
        html = sanitize('<a href="https://notshiitakee.com/">x</a>')
        self.assertIn('href="https://notshiitakee.com/"', html)
        self.assertIn('rel="noopener nofollow"', html)

    def test_off_site_images_are_dropped(self):
        html = sanitize('<p>a</p><img src="https://shiitakee.com/x.png"><img src="//cdn.example.com/y.png">'
                        '<img src="/media/products/src/r/abc-320.webp" alt="ok">')
        self.assertEqual(html, '<p>a</p><img src="/media/products/src/r/abc-320.webp" alt="ok">')

    def test_disallowed_tags_and_attributes_are_stripped(self):
        html = sanitize('<h1 onclick="x()">T</h1><p style="color:red">b</p><iframe src="x"></iframe>')
        self.assertEqual(html, 'T<p>b</p>')

    def test_entities_survive(self):
        self.assertEqual(sanitize('<p>a &amp; b &lt;c&gt;</p>'), '<p>a &amp; b &lt;c&gt;</p>')


class NormalizeTests(TestCase):
    def test_arabic_variants_fold(self):
        self.assertEqual(normalize_ar('  أَحْمَـــد  إبراهيم آمنة ٱلقرية مستشفى  ٣٤ '), 'احمد ابراهيم امنه القريه مستشفي 34')

    def test_latin_is_lowercased(self):
        self.assertEqual(normalize_ar('Shiitake HONEY'), 'shiitake honey')


class OrderAndSettingsTests(TestCase):
    def test_order_reference_format(self):
        egypt = Country.objects.get(iso2='EG')
        order = Order.objects.create(
            idempotency_key='5c7d0d43-6a66-4cb0-9e3e-0c3e1f0d5a11',
            customer_name='Test', phone='+201000000000', country=egypt, country_name=egypt.name_ar,
            city=egypt.cities.first(), city_name='x', address='addr',
        )
        self.assertRegex(order.reference, rf'^SK-[{REFERENCE_ALPHABET}]{{6}}$')

    def test_store_settings_is_a_singleton(self):
        first = StoreSettings.get_solo()
        self.assertEqual(first.whatsapp_number, '201026269640')
        first.shipping_fee = Decimal('30')
        first.save()
        self.assertEqual(StoreSettings.get_solo().pk, first.pk)
        self.assertEqual(StoreSettings.objects.count(), 1)
        self.assertEqual(StoreSettings.get_solo().shipping_fee, Decimal('30.00'))
