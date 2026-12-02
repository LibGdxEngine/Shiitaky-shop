import io
import json
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image

from product.store.importer import ShiitakeeImporter
from product.store.models import Category, Product, ProductImage
from product.store.tests.utils import TempMediaMixin

FIXTURE = Path(__file__).parent / 'fixtures' / 'products_small.json'


def write_image(path, size=(900, 700), color=(160, 110, 40)):
    Image.new('RGB', size, color).save(path)


class ImporterTestBase(TempMediaMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp(prefix='store-import-'))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.images = self.tmp / 'images'
        self.images.mkdir()
        write_image(self.images / '501.png')
        write_image(self.images / '503.jpg', color=(90, 60, 150))
        # 502 is deliberately missing; a non-numeric file must be ignored.
        (self.images / 'notes.txt').write_text('not an image', encoding='utf-8')
        patcher = mock.patch('product.store.revalidation._enqueue')
        self.enqueue = patcher.start()
        self.addCleanup(patcher.stop)

    def run_import(self, **kwargs):
        importer = ShiitakeeImporter(FIXTURE, self.images, **kwargs)
        with self.captureOnCommitCallbacks(execute=True):
            importer.run()
        return importer

    def stored_files(self):
        _, files = default_storage.listdir('products/src')
        renditions = default_storage.listdir('products/src/r')[1] if default_storage.exists('products/src/r') else []
        return files, renditions


class ImportIdempotencyTests(ImporterTestBase):
    def test_second_run_creates_nothing_and_keeps_admin_flags(self):
        first = self.run_import()
        self.assertEqual(first.stats['products']['created'], 3)
        self.assertEqual(first.stats['categories']['created'], 4)
        counts = (Product.objects.count(), Category.objects.count(), ProductImage.objects.count())
        files = self.stored_files()

        honey = Product.objects.get(source_id=1001)
        honey.is_featured = True
        honey.is_active = False
        honey.seo_title = 'admin title'
        honey.save()

        second = self.run_import()
        self.assertEqual(second.stats['products']['created'], 0)
        self.assertEqual(second.stats['products']['updated'], 0)
        self.assertEqual(second.stats['products']['unchanged'], 3)
        self.assertEqual(second.stats['categories']['created'], 0)
        self.assertEqual(second.stats['images']['created'], 0)
        self.assertEqual(second.stats['files'].get('written', 0), 0)
        self.assertEqual((Product.objects.count(), Category.objects.count(), ProductImage.objects.count()), counts)
        self.assertEqual(self.stored_files(), files)

        honey.refresh_from_db()
        self.assertTrue(honey.is_featured)
        self.assertFalse(honey.is_active)
        self.assertEqual(honey.seo_title, 'admin title')

    def test_source_change_updates_importer_fields_only(self):
        self.run_import()
        Product.objects.filter(source_id=1003).update(name='old', is_bestseller=True)
        importer = self.run_import()
        self.assertEqual(importer.stats['products']['updated'], 1)
        product = Product.objects.get(source_id=1003)
        self.assertEqual(product.name, 'مقطر اللافندر')
        self.assertTrue(product.is_bestseller)


class ImportMappingTests(ImporterTestBase):
    def setUp(self):
        super().setUp()
        self.importer = self.run_import()

    def test_sale_price_only_when_on_sale_and_lower(self):
        honey = Product.objects.get(source_id=1001)
        self.assertEqual(honey.sale_price, Decimal('80.00'))
        self.assertTrue(honey.on_sale)
        self.assertEqual(honey.price, Decimal('80.00'))
        cream = Product.objects.get(source_id=1002)  # on_sale but sale >= regular
        self.assertIsNone(cream.sale_price)
        self.assertFalse(cream.on_sale)
        lavender = Product.objects.get(source_id=1003)  # sale_price present but not on_sale
        self.assertIsNone(lavender.sale_price)
        self.assertEqual(lavender.price, Decimal('90.00'))

    def test_slugs_categories_and_visibility(self):
        honey = Product.objects.get(source_id=1001)
        self.assertEqual(honey.slug, 'عسل-سدر-جبلي-بري')
        self.assertEqual(set(honey.categories.values_list('source_id', flat=True)), {110, 79})
        self.assertEqual(honey.primary_category.source_id, 110)
        self.assertTrue(honey.is_active)
        self.assertEqual(honey.rating_average, Decimal('0'))
        self.assertEqual(honey.review_count, 0)

        cream = Product.objects.get(source_id=1002)
        self.assertFalse(cream.is_active)
        self.assertFalse(cream.in_stock)
        self.assertEqual(cream.low_stock_remaining, 2)

        lavender = Product.objects.get(source_id=1003)  # one active + one inactive category
        self.assertTrue(lavender.is_active)
        self.assertEqual(lavender.primary_category.source_id, 79)

        self.assertEqual(Category.objects.get(source_id=110).slug, 'عسل-طبيعى')
        self.assertFalse(Category.objects.get(source_id=58).is_active)
        self.assertFalse(Category.objects.get(source_id=57).is_active)
        self.assertTrue(Category.objects.get(source_id=79).is_active)

    def test_description_is_markdown_sanitised(self):
        honey = Product.objects.get(source_id=1001)
        self.assertIn('<h2>وصف المنتج</h2>', honey.description_html)
        self.assertNotIn('<script', honey.description_html)
        self.assertNotIn('<h1', honey.description_html)
        self.assertNotIn('<img', honey.description_html)  # remote image dropped
        self.assertNotIn('# عسل', honey.description_html)  # the broken description_html is ignored
        lavender = Product.objects.get(source_id=1003)
        self.assertIn('<h2>الاستخدام</h2>', lavender.description_html)
        self.assertIn('<li>رش على الوجه</li>', lavender.description_html)

    def test_missing_image_warns_and_alt_falls_back(self):
        self.assertEqual(self.importer.stats['images']['missing'], 1)
        self.assertTrue(any('502' in message for message in self.importer.warnings))
        cream = Product.objects.get(source_id=1002)
        self.assertEqual(cream.images.count(), 1)
        self.assertEqual(cream.images.get().alt, cream.name)
        self.assertEqual(ProductImage.objects.get(source_image_id=503).alt, 'زجاجة لافندر')

    def test_shared_image_is_stored_once(self):
        rows = ProductImage.objects.filter(source_image_id=501)
        self.assertEqual(rows.count(), 2)
        self.assertEqual(len({row.image.name for row in rows}), 1)
        self.assertEqual(len({json.dumps(row.renditions, sort_keys=True) for row in rows}), 1)
        files, renditions = self.stored_files()
        self.assertEqual(len(files), 2)  # 501 and 503 originals
        self.assertEqual(len(renditions), 4)  # 900px wide: 320 + 640 for each original
        first = rows.first()
        self.assertEqual((first.width, first.height), (900, 700))
        self.assertEqual(first.image.name, f'products/src/{first.image.name.rsplit("/", 1)[1]}')
        self.assertTrue(first.image.name.endswith('.webp'))

        again = self.run_import()
        self.assertEqual(again.stats['images']['created'], 0)
        self.assertEqual(ProductImage.objects.filter(source_image_id=501).count(), 2)
        self.assertEqual(self.stored_files(), (files, renditions))

    def test_no_old_shop_value_in_exposed_fields(self):
        exposed = []
        for product in Product.objects.all():
            exposed += [product.name, product.slug, product.short_description, product.description_html,
                        product.sku, product.brand, json.dumps(product.tags), product.hero_image.name or '']
            for image in product.images.all():
                exposed += [image.image.name, image.alt, json.dumps(image.renditions)]
            self.assertIn('shiitakee.com', product.source_url)  # stored, never serialised
        for category in Category.objects.all():
            exposed += [category.name, category.slug, category.description, category.image.name or '']
        self.assertFalse([value for value in exposed if 'shiitakee' in value])
        cream = Product.objects.get(source_id=1002)
        self.assertIn('our shop', cream.description_html)  # link unwrapped to text


class ImportRevalidationTests(ImporterTestBase):
    def test_one_revalidation_per_run(self):
        self.run_import()
        self.enqueue.assert_called_once_with(['blog', 'catalog'])
        self.enqueue.reset_mock()
        self.run_import()
        self.enqueue.assert_called_once_with(['blog', 'catalog'])

    def test_dry_run_rolls_back_without_revalidation_or_files(self):
        media = self.tmp / 'media'
        with override_settings(MEDIA_ROOT=str(media)):
            importer = self.run_import(dry_run=True)
        self.assertEqual(importer.stats['products']['created'], 3)
        self.enqueue.assert_not_called()
        self.assertEqual(Product.objects.count(), 0)
        self.assertEqual(Category.objects.count(), 0)
        self.assertFalse(media.exists())

    def test_command_summary(self):
        out = io.StringIO()
        err = io.StringIO()
        with self.captureOnCommitCallbacks(execute=True):
            call_command('import_shiitakee_products', source=str(FIXTURE), images=str(self.images),
                         stdout=out, stderr=err)
        self.assertIn('products: created=3', out.getvalue())
        self.assertIn('502', err.getvalue())
        self.enqueue.assert_called_once()


class SeedHomeTests(ImporterTestBase):
    def test_seed_flags_products_and_categories_idempotently(self):
        home_images = self.tmp / 'img'
        (home_images / 'hero').mkdir(parents=True)
        (home_images / 'c').mkdir()
        write_image(home_images / 'hero' / '1001.webp', size=(700, 700))
        write_image(home_images / 'c' / '1003.webp', size=(300, 300))
        seed = self.tmp / 'home_seed.json'
        seed.write_text(json.dumps({
            'hero': [{'product_id': 1001, 'order': 0, 'image': 'hero/1001.webp'},
                     {'product_id': 9999, 'order': 1, 'image': '../outside.webp'}],
            'bestsellers': [1003],
            'categories': [{'category_id': 79, 'order': 0, 'icon': 'c/1003.webp'}],
        }), encoding='utf-8')

        importer = self.run_import(home_seed=seed, home_images_dir=home_images)
        self.assertEqual(importer.stats['home']['missing'], 1)
        honey = Product.objects.get(source_id=1001)
        self.assertTrue(honey.is_featured)
        self.assertTrue(honey.hero_image.name.startswith('products/hero/'))
        self.assertTrue(honey.hero_renditions)
        self.assertTrue(Product.objects.get(source_id=1003).is_bestseller)
        water = Category.objects.get(source_id=79)
        self.assertTrue(water.show_on_home)
        self.assertTrue(water.image.name.startswith('categories/'))

        again = self.run_import(home_seed=seed, home_images_dir=home_images)
        self.assertEqual(again.stats['home']['updated'], 0)
        self.assertEqual(Product.objects.get(source_id=1001).hero_image.name, honey.hero_image.name)

    def test_repo_seed_has_no_old_shop_links(self):
        seed_path = Path(__file__).resolve().parents[1] / 'fixtures' / 'home_seed.json'
        text = seed_path.read_text(encoding='utf-8')
        self.assertNotIn('shiitakee.com', text)
        seed = json.loads(text)
        self.assertEqual(len(seed['hero']), 5)
        self.assertEqual(len(seed['categories']), 15)
