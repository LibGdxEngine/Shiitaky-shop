"""
Idempotent importer for the scraped shiitakee catalog (``shiitakee_products/products.json``).

The source file and its images are untrusted input: they are only parsed as JSON and decoded as
images, never executed. Remote URLs in the source are never fetched or stored, except the product
page URL, which is kept in the never-serialised ``Product.source_url`` (FC1).

Ownership rules: the importer owns a product's name, slug, sku, brand, tags, prices, stock,
descriptions, categories, primary category and source_url. Everything else (is_active after
creation, landing flags, hero image, related products, SEO, ratings) belongs to the admin and is
never overwritten by a re-import.
"""

import hashlib
import io
import json
import re
from collections import Counter
from contextlib import nullcontext
from decimal import Decimal, InvalidOperation
from pathlib import Path

import markdown
from django.core.files import File
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils.html import strip_tags
from django.utils.text import slugify
from PIL import Image, ImageOps

from product.store import revalidation
from product.store.models import Category, Product, ProductImage
from product.store.text import sanitize, unique_slug

# The English cosmetics categories are imported hidden; an admin can enable them.
INACTIVE_CATEGORY_SLUGS = frozenset({'clear', 'hair-care', 'make-up', 'skincare', 'uncategorized'})
IMAGE_EXTENSIONS = frozenset({'.png', '.jpg', '.jpeg', '.webp'})
ORIGINAL_MAX_SIDE = 1600
ORIGINAL_QUALITY = 85
PRODUCT_IMAGE_DIR = 'products/src'
# Markdown's h1 repeats the product title; the storefront allowlist starts at h2.
_H1 = re.compile(r'<(/?)h1>')


def _decimal(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = Decimal(str(value)).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return None
    return result if result.is_finite() and result >= 0 else None


def _int(value):
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _text(value, limit=None):
    text = strip_tags(str(value or '')).strip()
    return text[:limit] if limit else text


def render_description(markdown_text):
    """
    Markdown -> storefront-safe HTML. The source's own ``description_html`` is broken (it wraps raw
    Markdown in <p>) and is ignored.
    """
    if not markdown_text:
        return ''
    html = markdown.markdown(str(markdown_text))
    return sanitize(_H1.sub(r'<\1h2>', html))


def sale_price_for(item, regular):
    sale = _decimal(item.get('sale_price'))
    if item.get('on_sale') is True and sale is not None and regular is not None and sale < regular:
        return sale
    return None


class ShiitakeeImporter:
    def __init__(self, source, images_dir=None, *, skip_images=False, dry_run=False, limit=None,
                 home_seed=None, home_images_dir=None):
        self.source = Path(source)
        self.images_dir = Path(images_dir) if images_dir else None
        self.skip_images = skip_images
        self.dry_run = dry_run
        self.limit = limit
        self.home_seed = Path(home_seed) if home_seed else None
        self.home_images_dir = Path(home_images_dir) if home_images_dir else None
        self.stats = {name: Counter() for name in ('categories', 'products', 'images', 'files', 'home')}
        self.warnings = []
        self._image_index = None
        # stored name -> rendition metadata, so a shared source image is encoded once per run.
        self._stored = {}

    # -- entry point -------------------------------------------------------------------------

    def run(self):
        data = self._load(self.source)
        categories = data.get('categories') if isinstance(data, dict) else None
        products = data.get('products') if isinstance(data, dict) else None
        if not isinstance(categories, list) or not isinstance(products, list):
            raise ValueError('source must be an object with "categories" and "products" lists')
        if self.limit is not None:
            products = products[: self.limit]

        with revalidation.suppress_revalidation():
            with transaction.atomic() if self.dry_run else nullcontext():
                by_source = self.import_categories(categories)
                for item in products:
                    if isinstance(item, dict):
                        with transaction.atomic():
                            self.import_product(item, by_source)
                if self.home_seed:
                    self.seed_home(self._load(self.home_seed))
                if self.dry_run:
                    transaction.set_rollback(True)
        if not self.dry_run:
            # One revalidation for the whole run, after the suppressed per-row signals.
            revalidation.revalidate(['catalog', 'blog'])
        return self.stats

    def warn(self, message):
        self.warnings.append(message)

    @staticmethod
    def _load(path):
        with open(path, encoding='utf-8') as handle:
            return json.load(handle)

    # -- categories --------------------------------------------------------------------------

    def import_categories(self, items):
        """
        Two passes: upsert every category by source_id, then link parents once all exist.
        """
        by_source = {}
        rows = [item for item in items if isinstance(item, dict) and _int(item.get('id')) is not None]
        for item in rows:
            source_id = _int(item['id'])
            category = Category.objects.filter(source_id=source_id).first()
            name = _text(item.get('name'), 200) or str(source_id)
            fields = {'name': name, 'description': _text(item.get('description'))}
            source_slug = slugify(str(item.get('slug') or ''), allow_unicode=True)
            if category is None:
                category = Category(source_id=source_id, is_active=source_slug not in INACTIVE_CATEGORY_SLUGS, **fields)
                category.slug = self._slug(category, source_slug, name)
                category.save()
                self.stats['categories']['created'] += 1
            else:
                changed = [field for field, value in fields.items() if getattr(category, field) != value]
                for field in changed:
                    setattr(category, field, fields[field])
                slug = self._slug(category, source_slug, name)
                if slug != category.slug:
                    category.slug = slug
                    changed.append('slug')
                if changed:
                    category.save(update_fields=changed)
                self.stats['categories']['updated' if changed else 'unchanged'] += 1
            by_source[source_id] = category

        for item in rows:
            category = by_source[_int(item['id'])]
            parent = by_source.get(_int(item.get('parent')))
            parent_id = parent.pk if parent and parent.pk != category.pk else None
            if category.parent_id != parent_id:
                category.parent_id = parent_id
                category.save(update_fields=['parent'])
        return by_source

    @staticmethod
    def _slug(instance, source_slug, name):
        """
        Keeps the source slug exactly (Arabic included) unless it is invalid or taken.
        """
        model = type(instance)
        max_length = model._meta.get_field('slug').max_length
        slug = source_slug[:max_length].strip('-')
        if slug:
            taken = model._default_manager.filter(slug=slug)
            if not instance._state.adding:
                taken = taken.exclude(pk=instance.pk)
            if not taken.exists():
                return slug
        # unique_slug excludes the instance itself, so a suffixed slug stays stable across runs.
        return unique_slug(instance, slug or name)

    # -- products ----------------------------------------------------------------------------

    def import_product(self, item, categories_by_source):
        source_id = _int(item.get('id'))
        name = _text(item.get('name'), 255)
        regular = _decimal(item.get('regular_price'))
        if regular is None:
            regular = _decimal(item.get('price'))
        if source_id is None or not name or regular is None:
            self.warn(f'product {item.get("id")!r}: missing id, name or price; skipped')
            self.stats['products']['skipped'] += 1
            return None

        categories = []
        for category_id in item.get('category_ids') or []:
            category = categories_by_source.get(_int(category_id))
            if category is not None and category not in categories:
                categories.append(category)
        active = [category for category in categories if category.is_active]
        primary = (active or categories or [None])[0]
        brands = [_text(brand, 120) for brand in item.get('brands') or [] if _text(brand)]
        low_stock = _int(item.get('low_stock_remaining'))
        source_url = str(item.get('url') or '')
        fields = {
            'name': name,
            'sku': _text(item.get('sku'), 100),
            'brand': brands[0] if brands else '',
            'tags': [_text(tag) for tag in item.get('tags') or [] if _text(tag)],
            'short_description': _text(item.get('short_description')),
            'description_html': render_description(item.get('description')),
            'regular_price': regular,
            'sale_price': sale_price_for(item, regular),
            'in_stock': item.get('in_stock') is not False,
            'low_stock_remaining': low_stock if low_stock is not None and low_stock >= 0 else None,
            'source_url': source_url if len(source_url) <= 500 and source_url.startswith('https://') else '',
            'primary_category': primary,
        }
        source_slug = slugify(str(item.get('slug') or ''), allow_unicode=True)

        product = Product.objects.filter(source_id=source_id).first()
        if product is None:
            # A product whose categories are all hidden starts hidden; afterwards is_active is the admin's.
            product = Product(source_id=source_id, is_active=bool(active) or not categories, **fields)
            product.slug = self._slug(product, source_slug, name)
            product.save()
            product.categories.set(categories)
            self.stats['products']['created'] += 1
        else:
            changed = [field for field, value in fields.items() if getattr(product, field) != value]
            for field in changed:
                setattr(product, field, fields[field])
            slug = self._slug(product, source_slug, name)
            if slug != product.slug:
                product.slug = slug
                changed.append('slug')
            if changed:
                product.save(update_fields=changed)
            if set(product.categories.values_list('pk', flat=True)) != {category.pk for category in categories}:
                product.categories.set(categories)
                changed.append('categories')
            self.stats['products']['updated' if changed else 'unchanged'] += 1

        if not self.skip_images:
            self.import_images(product, item.get('images') or [])
        return product

    # -- images ------------------------------------------------------------------------------

    @property
    def image_index(self):
        """
        image_id -> local file. Only ``<digits>.<image ext>`` files count; remote URLs are ignored.
        """
        if self._image_index is None:
            self._image_index = {}
            if self.images_dir and self.images_dir.is_dir():
                for path in self.images_dir.iterdir():
                    if path.is_file() and path.stem.isdigit() and path.suffix.lower() in IMAGE_EXTENSIONS:
                        self._image_index[int(path.stem)] = path
            else:
                self.warn(f'images directory not found: {self.images_dir}')
        return self._image_index

    def import_images(self, product, images):
        for fallback_position, image in enumerate(images):
            if not isinstance(image, dict):
                continue
            image_id = _int(image.get('image_id'))
            if image_id is None:
                self.warn(f'product {product.source_id}: image without id; skipped')
                self.stats['images']['missing'] += 1
                continue
            if ProductImage.objects.filter(product=product, source_image_id=image_id).exists():
                self.stats['images']['unchanged'] += 1
                continue
            path = self.image_index.get(image_id)
            if path is None:
                self.warn(f'product {product.source_id}: image {image_id} has no local file; skipped')
                self.stats['images']['missing'] += 1
                continue
            name = self.store_file(path)
            if name is None:
                continue
            self.stats['images']['created'] += 1
            if self.dry_run:
                continue
            position = _int(image.get('position'))
            row = ProductImage(
                product=product,
                source_image_id=image_id,
                alt=_text(image.get('alt'), 255) or product.name[:255],
                position=position if position is not None and position >= 0 else fallback_position,
            )
            row.image.name = name
            meta = self._stored.get(name) or self._existing_meta(name)
            if meta:
                row.renditions, row.width, row.height, row.checksum = meta
            row.save()
            self._stored[name] = (row.renditions, row.width, row.height, row.checksum)

    @staticmethod
    def _existing_meta(name):
        row = ProductImage.objects.filter(image=name).exclude(renditions={}).first()
        if row is None or row.renditions.get('source') != name:
            return None
        return row.renditions, row.width, row.height, row.checksum

    def store_file(self, path):
        """
        Writes a WebP original (<= 1600px, q85) named by the source file's sha256 and returns its
        storage name. A file already stored under that hash is reused, never re-encoded.
        """
        try:
            data = path.read_bytes()
        except OSError as exc:
            self.warn(f'{path.name}: unreadable ({type(exc).__name__}); skipped')
            self.stats['images']['failed'] += 1
            return None
        name = f'{PRODUCT_IMAGE_DIR}/{hashlib.sha256(data).hexdigest()[:16]}.webp'
        if name in self._stored or default_storage.exists(name):
            self.stats['files']['reused'] += 1
            self._stored.setdefault(name, None)
            return name
        try:
            with Image.open(io.BytesIO(data)) as source:
                image = ImageOps.exif_transpose(source)
                if image.mode not in ('RGB', 'RGBA'):
                    has_alpha = 'A' in image.getbands() or 'transparency' in image.info
                    image = image.convert('RGBA' if has_alpha else 'RGB')
                image.thumbnail((ORIGINAL_MAX_SIDE, ORIGINAL_MAX_SIDE), Image.Resampling.LANCZOS)
                buffer = io.BytesIO()
                image.save(buffer, 'WEBP', quality=ORIGINAL_QUALITY)
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            self.warn(f'{path.name}: not a usable image ({type(exc).__name__}); skipped')
            self.stats['images']['failed'] += 1
            return None
        self.stats['files']['written'] += 1
        self._stored.setdefault(name, None)
        if self.dry_run:
            return name
        return default_storage.save(name, ContentFile(buffer.getvalue()))

    # -- landing seed ------------------------------------------------------------------------

    def _seed_file(self, relative):
        """
        Resolves a seed-relative image path inside home_images_dir, refusing anything that escapes it.
        """
        if not self.home_images_dir or not relative:
            return None
        base = self.home_images_dir.resolve()
        path = (base / str(relative)).resolve()
        if base not in path.parents or not path.is_file():
            return None
        return path

    def seed_home(self, seed):
        """
        Applies the landing seed: hero products, bestsellers and the home category strip. Images
        are only attached when the field is empty, so admin replacements survive.
        """
        stats = self.stats['home']
        if not isinstance(seed, dict):
            raise ValueError('home seed must be an object')
        if self.home_images_dir is None or not self.home_images_dir.is_dir():
            self.warn(f'home images directory not found: {self.home_images_dir}; images not attached')

        for entry in seed.get('hero') or []:
            product = Product.objects.filter(source_id=_int(entry.get('product_id'))).first()
            if product is None:
                self.warn(f'home seed: hero product {entry.get("product_id")} not imported')
                stats['missing'] += 1
                continue
            values = {'is_featured': True, 'featured_order': _int(entry.get('order')) or 0}
            changed = [field for field, value in values.items() if getattr(product, field) != value]
            for field in changed:
                setattr(product, field, values[field])
            if not product.hero_image:
                path = self._seed_file(entry.get('image'))
                if path is not None:
                    with path.open('rb') as handle:
                        product.hero_image.save(f'{product.source_id}.webp', File(handle), save=False)
                    changed.append('hero_image')
            self._save_seeded(product, changed)

        for source_id in seed.get('bestsellers') or []:
            product = Product.objects.filter(source_id=_int(source_id)).first()
            if product is None:
                self.warn(f'home seed: bestseller {source_id} not imported')
                stats['missing'] += 1
                continue
            self._save_seeded(product, [] if product.is_bestseller else ['is_bestseller'], is_bestseller=True)

        for entry in seed.get('categories') or []:
            category = Category.objects.filter(source_id=_int(entry.get('category_id'))).first()
            if category is None:
                self.warn(f'home seed: category {entry.get("category_id")} not imported')
                stats['missing'] += 1
                continue
            values = {'show_on_home': True, 'home_order': _int(entry.get('order')) or 0}
            changed = [field for field, value in values.items() if getattr(category, field) != value]
            for field in changed:
                setattr(category, field, values[field])
            if not category.image:
                path = self._seed_file(entry.get('icon'))
                if path is not None:
                    with path.open('rb') as handle:
                        category.image.save(f'{category.source_id}.webp', File(handle), save=False)
                    changed.append('image')
            self._save_seeded(category, changed)

    def _save_seeded(self, instance, changed, **values):
        for field, value in values.items():
            setattr(instance, field, value)
        if changed:
            instance.save(update_fields=changed)
        self.stats['home']['updated' if changed else 'unchanged'] += 1
