from decimal import ROUND_HALF_UP, Decimal

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.db import transaction
from django.db.models import Count
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.html import format_html

from product.store import revalidation
from product.store.models import (
    Category,
    City,
    Country,
    CustomerProfile,
    Order,
    OrderItem,
    Product,
    ProductImage,
    ProductReview,
    StoreSettings,
    recompute_rating,
)

STORE_ADMIN_MEDIA = {'all': ('store/store_admin.css',)}


def thumbnail(field_file, renditions=None, size=40):
    """
    A small preview, preferring the smallest WebP rendition over the original upload.
    """
    if not field_file:
        return '—'
    smallest = sorted(((renditions or {}).get('renditions') or {}).items(), key=lambda item: int(item[0]))
    url = settings.MEDIA_URL + smallest[0][1] if smallest else field_file.url
    return format_html(
        '<img src="{}" width="{}" height="{}" style="object-fit:cover;border-radius:4px" alt="">', url, size, size,
    )


# ------------------------------------------------------------------------------
# Catalog
# ------------------------------------------------------------------------------
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('thumb', 'name', 'parent', 'product_count', 'is_active', 'show_on_home', 'home_order')
    list_editable = ('show_on_home', 'home_order')
    list_filter = ('is_active', 'show_on_home')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    autocomplete_fields = ('parent',)
    readonly_fields = ('thumb',)

    class Media:
        css = STORE_ADMIN_MEDIA

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_product_count=Count('products', distinct=True))

    @admin.display(description='Products', ordering='_product_count')
    def product_count(self, obj):
        return obj._product_count

    @admin.display(description='Image')
    def thumb(self, obj):
        return thumbnail(obj.image, obj.renditions)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0
    fields = ('preview', 'image', 'alt', 'position')
    readonly_fields = ('preview',)

    @admin.display(description='Preview')
    def preview(self, obj):
        return thumbnail(obj.image, obj.renditions, size=64)


class ProductReviewInline(admin.TabularInline):
    model = ProductReview
    extra = 0
    fields = ('rating', 'name', 'title', 'status', 'is_verified_buyer', 'created_at')
    readonly_fields = fields
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class DiscountForm(forms.Form):
    percent = forms.DecimalField(min_value=Decimal('1'), max_value=Decimal('99'), decimal_places=2, label='Discount %')


def _flag_action(field, value, description):
    """
    Bulk flag change: one UPDATE, then a single revalidation for every affected product.
    """
    def action(modeladmin, request, queryset):
        ids = list(queryset.values_list('pk', flat=True))
        updated = queryset.update(**{field: value})
        revalidation.revalidate_products(ids)
        modeladmin.message_user(request, f'{updated} product(s) updated.', messages.SUCCESS)

    action.__name__ = f'set_{field}_{str(value).lower()}'
    return admin.action(description=description)(action)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'thumb', 'name', 'primary_category', 'regular_price', 'sale_price', 'on_sale', 'in_stock',
        'rating_average', 'is_featured', 'is_active',
    )
    list_display_links = ('thumb', 'name')
    list_editable = ('regular_price', 'sale_price', 'in_stock', 'is_featured', 'is_active')
    list_filter = ('categories', 'on_sale', 'in_stock', 'is_featured', 'is_bestseller', 'is_active')
    search_fields = ('name', 'sku', 'search_name')
    prepopulated_fields = {'slug': ('name',)}
    autocomplete_fields = ('categories', 'primary_category', 'related_products')
    readonly_fields = ('pending_reviews', 'price', 'on_sale', 'rating_average', 'review_count')
    exclude = ('source_url',)
    inlines = (ProductImageInline, ProductReviewInline)
    list_per_page = 50
    actions = (
        _flag_action('is_featured', True, 'Feature on the landing page'),
        _flag_action('is_featured', False, 'Remove from featured'),
        _flag_action('is_bestseller', True, 'Mark as bestseller'),
        _flag_action('is_bestseller', False, 'Unmark bestseller'),
        _flag_action('in_stock', True, 'Mark in stock'),
        _flag_action('in_stock', False, 'Mark out of stock'),
        _flag_action('is_active', True, 'Publish'),
        _flag_action('is_active', False, 'Unpublish'),
        'apply_discount',
        'clear_sale',
    )

    class Media:
        css = STORE_ADMIN_MEDIA

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('primary_category').prefetch_related('images')

    def view_on_site(self, obj):
        return f'{settings.STOREFRONT_URL.rstrip("/")}/products/{obj.slug}'

    @admin.display(description='Image')
    def thumb(self, obj):
        first = next(iter(obj.images.all()), None)
        return thumbnail(first.image, first.renditions) if first else '—'

    @admin.display(description='Reviews')
    def pending_reviews(self, obj):
        if not obj.pk:
            return '—'
        pending = obj.reviews.filter(status=ProductReview.Status.PENDING).count()
        if not pending:
            return 'No reviews waiting'
        url = reverse('admin:store_productreview_changelist') + f'?product__id__exact={obj.pk}&status=pending'
        return format_html('<a href="{}">{} reviews waiting</a>', url, pending)

    @admin.action(description='Apply a percentage discount')
    def apply_discount(self, request, queryset):
        if 'apply' in request.POST:
            form = DiscountForm(request.POST)
            if form.is_valid():
                factor = (Decimal('100') - form.cleaned_data['percent']) / Decimal('100')
                with transaction.atomic():
                    # save() per product so price/on_sale are recomputed and signals fire.
                    for product in queryset:
                        product.sale_price = (product.regular_price * factor).quantize(
                            Decimal('0.01'), rounding=ROUND_HALF_UP,
                        )
                        product.save()
                self.message_user(request, f'Discount applied to {queryset.count()} product(s).', messages.SUCCESS)
                return None
        else:
            form = DiscountForm()
        return TemplateResponse(request, 'admin/store/product/apply_discount.html', {
            **self.admin_site.each_context(request),
            'title': 'Apply discount',
            'opts': self.model._meta,
            'form': form,
            'queryset': queryset,
            'action_checkbox_name': admin.helpers.ACTION_CHECKBOX_NAME,
        })

    @admin.action(description='Clear sale price')
    def clear_sale(self, request, queryset):
        with transaction.atomic():
            for product in queryset.exclude(sale_price=None):
                product.sale_price = None
                product.save()
        self.message_user(request, 'Sale prices cleared.', messages.SUCCESS)


# ------------------------------------------------------------------------------
# Orders
# ------------------------------------------------------------------------------
class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ('product_link', 'name_snapshot', 'unit_price', 'regular_price_snapshot', 'quantity', 'line_total')
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description='Product')
    def product_link(self, obj):
        if not obj.product_id:
            return '—'
        return format_html(
            '<a href="{}">{}</a>', reverse('admin:store_product_change', args=[obj.product_id]), obj.product,
        )


def _status_action(status):
    def action(modeladmin, request, queryset):
        updated = queryset.update(status=status)
        modeladmin.message_user(request, f'{updated} order(s) marked {status}.', messages.SUCCESS)

    action.__name__ = f'mark_{status}'
    return admin.action(description=f'Mark as {Order.Status(status).label.lower()}')(action)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('reference', 'customer_name', 'phone', 'location', 'total', 'status', 'created_at')
    list_editable = ('status',)
    list_filter = ('status', 'created_at', 'country', 'city')
    search_fields = ('reference', 'phone', 'customer_name')
    date_hierarchy = 'created_at'
    inlines = (OrderItemInline,)
    readonly_fields = (
        'reference', 'whatsapp_link', 'phone_link', 'user', 'source', 'country_name', 'city_name',
        'subtotal', 'shipping_fee', 'shipping_waived', 'total', 'whatsapp_message', 'idempotency_key', 'request_hash',
        'ip_hash', 'created_at',
    )
    fieldsets = (
        (None, {'fields': ('reference', 'status', 'source', 'user', 'created_at')}),
        ('Customer', {'fields': (
            'customer_name', 'phone', 'whatsapp_link', 'phone_link', 'email', 'country', 'country_name',
            'city', 'city_name', 'address', 'notes',
        )}),
        ('Money', {'fields': ('subtotal', 'shipping_fee', 'shipping_waived', 'total')}),
        ('Records', {'classes': ('collapse',), 'fields': (
            'whatsapp_message', 'idempotency_key', 'request_hash', 'ip_hash',
        )}),
    )
    actions = [_status_action(status) for status in Order.Status.values]

    class Media:
        css = STORE_ADMIN_MEDIA

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('country', 'city')

    def has_add_permission(self, request):
        return False

    @admin.display(description='Location')
    def location(self, obj):
        return f'{obj.country_name} / {obj.city_name}'

    @admin.display(description='واتساب العميل')
    def whatsapp_link(self, obj):
        digits = ''.join(ch for ch in obj.phone or '' if ch.isdigit())
        if not digits:
            return '—'
        return format_html('<a href="https://wa.me/{}" target="_blank" rel="noopener">واتساب العميل</a>', digits)

    @admin.display(description='Call')
    def phone_link(self, obj):
        if not obj.phone:
            return '—'
        return format_html('<a href="tel:{}">{}</a>', obj.phone, obj.phone)


# ------------------------------------------------------------------------------
# Reviews
# ------------------------------------------------------------------------------
class ReviewStatusFilter(admin.SimpleListFilter):
    """
    Status filter that opens on the moderation queue (pending) instead of everything.
    """
    title = 'status'
    parameter_name = 'status'
    ALL = 'all'

    def lookups(self, request, model_admin):
        return [*ProductReview.Status.choices, (self.ALL, 'All')]

    def current(self):
        return self.value() or ProductReview.Status.PENDING

    def choices(self, changelist):
        for lookup, title in self.lookup_choices:
            yield {
                'selected': self.current() == str(lookup),
                'query_string': changelist.get_query_string({self.parameter_name: lookup}),
                'display': title,
            }

    def queryset(self, request, queryset):
        if self.current() == self.ALL:
            return queryset
        return queryset.filter(status=self.current())


def _moderate(status):
    def action(modeladmin, request, queryset):
        product_ids = set(queryset.values_list('product_id', flat=True))
        updated = queryset.update(status=status)
        for product_id in product_ids:
            recompute_rating(product_id)
        revalidation.revalidate_products(product_ids)
        modeladmin.message_user(request, f'{updated} review(s) {status}.', messages.SUCCESS)

    action.__name__ = f'mark_{status}'
    return admin.action(description=f'{"Approve" if status == "approved" else "Reject"} selected reviews')(action)


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'rating', 'name', 'is_verified_buyer', 'status', 'created_at')
    list_filter = (ReviewStatusFilter, 'rating', ('product', admin.RelatedOnlyFieldListFilter))
    search_fields = ('name', 'title', 'body', 'product__name')
    autocomplete_fields = ('product',)
    readonly_fields = ('user', 'is_verified_buyer', 'ip_hash', 'created_at')
    fields = (
        'product', 'rating', 'name', 'title', 'body', 'status', 'is_verified_buyer', 'admin_reply', 'user',
        'ip_hash', 'created_at',
    )
    actions = (_moderate(ProductReview.Status.APPROVED), _moderate(ProductReview.Status.REJECTED))

    class Media:
        css = STORE_ADMIN_MEDIA

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('product')

    def changelist_view(self, request, extra_context=None):
        pending = ProductReview.objects.filter(status=ProductReview.Status.PENDING).count()
        extra_context = {**(extra_context or {}), 'title': f'Reviews ({pending} pending)'}
        return super().changelist_view(request, extra_context=extra_context)


# ------------------------------------------------------------------------------
# Customers
# ------------------------------------------------------------------------------
@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'email', 'mobile', 'country', 'city', 'signup_method', 'date_joined')
    list_filter = ('country', 'city', 'signup_method')
    search_fields = ('user__first_name', 'user__last_name', 'user__email', 'mobile')
    readonly_fields = ('user', 'signup_method', 'orders_link', 'created_at')
    fields = ('user', 'mobile', 'country', 'city', 'address', 'signup_method', 'orders_link', 'created_at')

    class Media:
        css = STORE_ADMIN_MEDIA

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'country', 'city')

    def has_add_permission(self, request):
        # Profiles are created by the storefront sign-up, never by hand.
        return False

    @admin.display(description='Name', ordering='user__first_name')
    def full_name(self, obj):
        return obj.user.get_full_name() or '—'

    @admin.display(description='Email', ordering='user__email')
    def email(self, obj):
        return obj.user.email

    @admin.display(description='Joined', ordering='user__date_joined')
    def date_joined(self, obj):
        return obj.user.date_joined

    @admin.display(description='Orders')
    def orders_link(self, obj):
        count = Order.objects.filter(user_id=obj.user_id).count()
        url = reverse('admin:store_order_changelist') + f'?user__id__exact={obj.user_id}'
        return format_html('<a href="{}">{} order(s)</a>', url, count)


# ------------------------------------------------------------------------------
# Geo and settings
# ------------------------------------------------------------------------------
class CityInline(admin.TabularInline):
    model = City
    extra = 0
    fields = ('name_ar', 'name_en', 'shipping_fee', 'is_active', 'sort_order')


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ('name_ar', 'name_en', 'iso2', 'dial_code', 'is_active', 'sort_order')
    list_editable = ('is_active', 'sort_order')
    search_fields = ('name_ar', 'name_en', 'iso2')
    inlines = (CityInline,)

    class Media:
        css = STORE_ADMIN_MEDIA


@admin.register(StoreSettings)
class StoreSettingsAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'whatsapp_number', 'shipping_fee', 'free_shipping_threshold', 'order_max_items')

    class Media:
        css = STORE_ADMIN_MEDIA

    def has_add_permission(self, request):
        return not StoreSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
