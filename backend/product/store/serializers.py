from django.conf import settings
from django.core.files.storage import default_storage
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from product.store.models import Category, Product, ProductReview, StoreSettings

ORDER_MAX_LINES = 50


def media_url(name):
    return f'{settings.MEDIA_PUBLIC_BASE}{default_storage.url(name)}' if name else None


def image_payload(meta, alt=''):
    """
    A stored image and its WebP renditions (``refresh_renditions`` metadata) as public URLs.
    """
    if not meta or not meta.get('source'):
        return None
    return {
        'src': media_url(meta['source']),
        'width': meta.get('width'),
        'height': meta.get('height'),
        'alt': alt,
        'renditions': {width: media_url(name) for width, name in (meta.get('renditions') or {}).items()},
    }


def product_image_payload(image):
    payload = image_payload(image.renditions, image.alt)
    if payload is None and image.image:
        payload = {
            'src': media_url(image.image.name), 'width': image.width, 'height': image.height,
            'alt': image.alt, 'renditions': {},
        }
    return payload


def main_image_url(product, width):
    """The first image's ``width`` rendition (any rendition, else the original) as a public URL."""
    images = list(product.images.all())
    if not images:
        return None
    renditions = (images[0].renditions or {}).get('renditions') or {}
    original = images[0].image.name if images[0].image else None
    return media_url(renditions.get(width) or next(iter(renditions.values()), None) or original)


class ImageSerializer(serializers.Serializer):
    src = serializers.CharField()
    width = serializers.IntegerField(allow_null=True)
    height = serializers.IntegerField(allow_null=True)
    alt = serializers.CharField(allow_blank=True)
    renditions = serializers.DictField(child=serializers.CharField(), help_text='Width in px -> WebP URL.')


class PublicSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = StoreSettings
        fields = [
            'whatsapp_number', 'shipping_fee', 'shipping_note', 'order_max_items',
            'free_shipping_threshold', 'announcement_text',
        ]


class CategorySerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = [
            'id', 'name', 'slug', 'description', 'image', 'show_on_home', 'home_order', 'product_count',
            'seo_title', 'seo_description',
        ]

    @extend_schema_field(ImageSerializer(allow_null=True))
    def get_image(self, obj):
        return image_payload(obj.renditions, obj.name)


class CategoryRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug']


class ProductCardSerializer(serializers.ModelSerializer):
    discount_percent = serializers.IntegerField(read_only=True)
    thumb = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            'id', 'slug', 'name', 'price', 'regular_price', 'on_sale', 'discount_percent', 'in_stock',
            'rating_average', 'review_count', 'thumb', 'category_name',
        ]

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_category_name(self, obj):
        # Every card queryset selects primary_category, so this is never an extra query.
        return obj.primary_category.name if obj.primary_category_id else None

    @extend_schema_field(ImageSerializer(allow_null=True))
    def get_thumb(self, obj):
        images = list(obj.images.all())  # prefetched by every view that lists products
        return product_image_payload(images[0]) if images else None


class HeroProductSerializer(ProductCardSerializer):
    hero_image = serializers.SerializerMethodField()

    class Meta(ProductCardSerializer.Meta):
        fields = [*ProductCardSerializer.Meta.fields, 'short_description', 'hero_image']

    @extend_schema_field(ImageSerializer(allow_null=True))
    def get_hero_image(self, obj):
        return image_payload(obj.hero_renditions, obj.name)


class RatingSummarySerializer(serializers.Serializer):
    average = serializers.DecimalField(max_digits=3, decimal_places=2)
    count = serializers.IntegerField()
    distribution = serializers.DictField(child=serializers.IntegerField(), help_text='Stars "5" ... "1" -> count.')


class ProductDetailSerializer(ProductCardSerializer):
    images = serializers.SerializerMethodField()
    hero_image = serializers.SerializerMethodField()
    categories = CategoryRefSerializer(many=True, read_only=True)
    breadcrumb = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    related = serializers.SerializerMethodField()

    class Meta(ProductCardSerializer.Meta):
        fields = [
            *ProductCardSerializer.Meta.fields, 'sku', 'brand', 'tags', 'short_description', 'description_html',
            'low_stock_remaining', 'images', 'hero_image', 'categories', 'breadcrumb', 'rating', 'related',
            'seo_title', 'seo_description', 'updated_at',
        ]

    @extend_schema_field(ImageSerializer(many=True))
    def get_images(self, obj):
        return [payload for payload in map(product_image_payload, obj.images.all()) if payload]

    @extend_schema_field(ImageSerializer(allow_null=True))
    def get_hero_image(self, obj):
        return image_payload(obj.hero_renditions, obj.name)

    @extend_schema_field(CategoryRefSerializer(many=True))
    def get_breadcrumb(self, obj):
        trail, category, seen = [], obj.primary_category, set()
        while category is not None and category.pk not in seen:
            seen.add(category.pk)
            trail.insert(0, category)
            category = category.parent
        return CategoryRefSerializer(trail, many=True).data

    @extend_schema_field(RatingSummarySerializer)
    def get_rating(self, obj):
        return RatingSummarySerializer({
            'average': obj.rating_average,
            'count': obj.review_count,
            'distribution': self.context.get('distribution', {}),
        }).data

    @extend_schema_field(ProductCardSerializer(many=True))
    def get_related(self, obj):
        return ProductCardSerializer(self.context.get('related', []), many=True).data


class ProductSlugSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ['slug', 'updated_at', 'image']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        """The main image for the image sitemap."""
        return main_image_url(obj, '1024')


class CategorySlugSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['slug', 'updated_at']


class SlugsSerializer(serializers.Serializer):
    products = ProductSlugSerializer(many=True)
    categories = CategorySlugSerializer(many=True)


class SearchResultSerializer(serializers.ModelSerializer):
    thumb = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ['id', 'slug', 'name', 'price', 'regular_price', 'on_sale', 'thumb', 'in_stock']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_thumb(self, obj):
        return main_image_url(obj, '320')


class SearchResponseSerializer(serializers.Serializer):
    results = SearchResultSerializer(many=True)


class HomeTabSerializer(serializers.Serializer):
    key = serializers.CharField(help_text='"best", "offers" or the category slug.')
    label = serializers.CharField()
    category = CategoryRefSerializer(allow_null=True)
    products = ProductCardSerializer(many=True)


class HomePostSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    slug = serializers.CharField()
    title = serializers.CharField()
    excerpt = serializers.CharField(allow_blank=True)
    published_at = serializers.DateTimeField(allow_null=True)
    reading_minutes = serializers.IntegerField()
    cover = ImageSerializer(allow_null=True)


class HomeSettingsSerializer(serializers.Serializer):
    whatsapp_number = serializers.CharField()
    shipping_note = serializers.CharField(allow_blank=True)


class HomeSerializer(serializers.Serializer):
    hero = HeroProductSerializer(many=True)
    categories = CategorySerializer(many=True)
    tabs = HomeTabSerializer(many=True)
    honey = ProductCardSerializer(many=True)
    posts = HomePostSerializer(many=True)
    settings = HomeSettingsSerializer()


class CityRefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name_ar = serializers.CharField()


class CountrySerializer(serializers.Serializer):
    iso2 = serializers.CharField()
    name_ar = serializers.CharField()
    dial_code = serializers.CharField()
    mobile_pattern = serializers.CharField(allow_blank=True)
    cities = CityRefSerializer(many=True)


# --- Reviews --------------------------------------------------------------------------------

class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductReview
        fields = ['id', 'rating', 'name', 'title', 'body', 'is_verified_buyer', 'admin_reply', 'created_at']


class ReviewCreateSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    name = serializers.CharField(max_length=60, required=False, allow_blank=True, trim_whitespace=True)
    title = serializers.CharField(max_length=120, required=False, allow_blank=True)
    body = serializers.CharField(min_length=10, max_length=1000)
    website = serializers.CharField(
        required=False, allow_blank=True, help_text='Honeypot: leave empty. Bots that fill it are refused.',
    )

    def validate_website(self, value):
        if value:
            raise serializers.ValidationError('Leave this field empty.')
        return value

    def validate(self, attrs):
        user = self.context.get('user')
        if not (user and user.is_authenticated) and not attrs.get('name'):
            raise serializers.ValidationError({'name': 'This field is required.'})
        return attrs


class ReviewCreatedSerializer(serializers.Serializer):
    status = serializers.CharField()
    message = serializers.CharField()


# --- Cart and orders ------------------------------------------------------------------------

class CartItemInputSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1)


class QuoteRequestSerializer(serializers.Serializer):
    items = CartItemInputSerializer(many=True, allow_empty=True, max_length=ORDER_MAX_LINES)
    city = serializers.UUIDField(
        required=False, allow_null=True, default=None,
        help_text='City id for the delivery fee; omitted or unknown uses the default fee.',
    )


class QuoteLineSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    available = serializers.BooleanField()
    quantity = serializers.IntegerField()
    slug = serializers.CharField(allow_null=True)
    name = serializers.CharField(allow_null=True)
    price = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    regular_price = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    on_sale = serializers.BooleanField()
    in_stock = serializers.BooleanField()
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2)
    thumb = serializers.CharField(allow_null=True)


class QuoteResponseSerializer(serializers.Serializer):
    items = QuoteLineSerializer(many=True)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2)
    shipping_fee = serializers.DecimalField(max_digits=10, decimal_places=2)
    shipping_waived = serializers.BooleanField(help_text='True when the free-shipping threshold removed a fee.')
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    free_shipping_threshold = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    free_shipping_remaining = serializers.DecimalField(
        max_digits=12, decimal_places=2, allow_null=True,
        help_text='How much more to add for free shipping; 0 once reached, null when the offer is off.',
    )


class OrderCreateSerializer(serializers.Serializer):
    idempotency_key = serializers.UUIDField(help_text='Generated when the checkout form mounts; kept until success.')
    customer_name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=32)
    country = serializers.CharField(max_length=2, help_text='ISO 3166-1 alpha-2, e.g. EG.')
    city = serializers.UUIDField(help_text='City id; must belong to the country.')
    address = serializers.CharField(max_length=500)
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    items = CartItemInputSerializer(many=True, allow_empty=True, max_length=ORDER_MAX_LINES)
    save_to_profile = serializers.BooleanField(required=False, default=False)
    website = serializers.CharField(
        required=False, allow_blank=True, help_text='Honeypot: leave empty. Bots that fill it are refused.',
    )

    def validate_website(self, value):
        if value:
            raise serializers.ValidationError('Leave this field empty.')
        return value


class OrderLineSerializer(serializers.Serializer):
    product_id = serializers.UUIDField(allow_null=True)
    name = serializers.CharField()
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    regular_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    quantity = serializers.IntegerField()
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2)


class OrderCreatedSerializer(serializers.Serializer):
    reference = serializers.CharField()
    items = OrderLineSerializer(many=True)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2)
    shipping_fee = serializers.DecimalField(max_digits=10, decimal_places=2)
    shipping_waived = serializers.BooleanField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    whatsapp_url = serializers.CharField()
