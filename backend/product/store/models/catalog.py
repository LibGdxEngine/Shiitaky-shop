from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils.html import strip_tags
from django_prose_editor.fields import ProseEditorField

from apps.common.models import BaseModel
from product.store.images import refresh_renditions
from product.store.search import normalize_ar
from product.store.text import sanitize, unique_slug

# The editor offers exactly what text.sanitize keeps, so admins never lose formatting on save.
RICH_TEXT_EXTENSIONS = {
    'Bold': True,
    'Italic': True,
    'Heading': {'levels': [2, 3, 4]},
    'BulletList': True,
    'OrderedList': True,
    'ListItem': True,
    'Blockquote': True,
    'HardBreak': True,
    'Link': {'enableTarget': False, 'protocols': ['http', 'https', 'mailto', 'tel']},
}


def rich_text_field(**kwargs):
    return ProseEditorField(config={'extensions': RICH_TEXT_EXTENSIONS}, sanitize=True, blank=True, **kwargs)


class Category(BaseModel):
    source_id = models.PositiveIntegerField(unique=True, null=True, blank=True)
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, allow_unicode=True, blank=True)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT, related_name='children')
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='categories/', blank=True)
    renditions = models.JSONField(default=dict, blank=True, editable=False)
    is_active = models.BooleanField(default=True)
    show_on_home = models.BooleanField(default=False)
    home_order = models.PositiveIntegerField(default=0)
    seo_title = models.CharField(max_length=200, blank=True)
    seo_description = models.CharField(max_length=320, blank=True)

    class Meta:
        ordering = ['home_order', 'name']
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*args, **kwargs)
        refresh_renditions(self, 'image', 'renditions')


class Product(BaseModel):
    # Identity
    source_id = models.PositiveIntegerField(unique=True, null=True, blank=True)
    source_url = models.URLField(max_length=500, blank=True, help_text='Original shop URL. Never shown or serialised.')
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True, blank=True)
    sku = models.CharField(max_length=100, blank=True, db_index=True)
    brand = models.CharField(max_length=120, blank=True)
    tags = models.JSONField(default=list, blank=True)

    # Text
    short_description = models.TextField(blank=True)
    description_html = rich_text_field()

    # Pricing (EGP). price and on_sale are derived in save().
    regular_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0'))])
    sale_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal('0'))],
    )
    price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0'), editable=False)
    on_sale = models.BooleanField(default=False, editable=False)

    # Stock
    in_stock = models.BooleanField(default=True)
    low_stock_remaining = models.PositiveIntegerField(null=True, blank=True)

    # Classification
    categories = models.ManyToManyField(Category, blank=True, related_name='products')
    primary_category = models.ForeignKey(
        Category, null=True, blank=True, on_delete=models.SET_NULL, related_name='primary_products',
    )

    # Visibility and landing
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    featured_order = models.PositiveIntegerField(default=0)
    is_bestseller = models.BooleanField(default=False)
    hero_image = models.ImageField(upload_to='products/hero/', blank=True)
    hero_renditions = models.JSONField(default=dict, blank=True, editable=False)

    related_products = models.ManyToManyField('self', symmetrical=False, blank=True, related_name='related_to')

    # Reviews (maintained by product.store.models.reviews.recompute_rating)
    rating_average = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal('0'), editable=False)
    review_count = models.PositiveIntegerField(default=0, editable=False)

    # Search (normalised; see product.store.search)
    search_name = models.TextField(blank=True, editable=False)
    search_extra = models.TextField(blank=True, editable=False)

    seo_title = models.CharField(max_length=200, blank=True)
    seo_description = models.CharField(max_length=320, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active', 'on_sale'], name='store_prod_active_sale_idx'),
            models.Index(fields=['is_active', 'is_featured', 'featured_order'], name='store_prod_featured_idx'),
        ]

    def __str__(self):
        return self.name

    @property
    def discount_percent(self):
        if not self.on_sale or not self.regular_price:
            return 0
        return int(round((1 - self.sale_price / self.regular_price) * 100))

    def compute_pricing(self):
        self.on_sale = self.sale_price is not None and self.sale_price < self.regular_price
        self.price = self.sale_price if self.on_sale else self.regular_price

    def build_search_extra(self):
        parts = list(self.categories.values_list('name', flat=True)) if self.pk and not self._state.adding else []
        parts += [str(tag) for tag in (self.tags or [])]
        parts.append(strip_tags(self.short_description or ''))
        return normalize_ar(' '.join(parts))

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        self.description_html = sanitize(self.description_html)
        self.compute_pricing()
        self.search_name = normalize_ar(' '.join(filter(None, [self.name, self.sku, self.brand])))
        self.search_extra = self.build_search_extra()
        update_fields = kwargs.get('update_fields')
        if update_fields is not None:
            # Derived columns must follow their inputs even on partial saves.
            kwargs['update_fields'] = set(update_fields) | {'price', 'on_sale', 'search_name', 'search_extra', 'description_html'}
        super().save(*args, **kwargs)
        refresh_renditions(self, 'hero_image', 'hero_renditions')


class ProductImage(BaseModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='products/src/')
    alt = models.CharField(max_length=255, blank=True)
    position = models.PositiveIntegerField(default=0)
    source_image_id = models.PositiveIntegerField(null=True, blank=True)
    width = models.PositiveIntegerField(null=True, blank=True, editable=False)
    height = models.PositiveIntegerField(null=True, blank=True, editable=False)
    renditions = models.JSONField(default=dict, blank=True, editable=False)
    checksum = models.CharField(max_length=64, blank=True, db_index=True, editable=False)

    class Meta:
        ordering = ['position', 'created_at']
        constraints = [
            # Source images are shared across products, so the id is unique per product only.
            models.UniqueConstraint(fields=['product', 'source_image_id'], name='store_productimage_unique_source'),
        ]

    def __str__(self):
        return self.alt or self.image.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        meta = refresh_renditions(self, 'image', 'renditions')
        if meta:
            self.width, self.height, self.checksum = meta['width'], meta['height'], meta['checksum']
            ProductImage.objects.filter(pk=self.pk).update(width=self.width, height=self.height, checksum=self.checksum)
