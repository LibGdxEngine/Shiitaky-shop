"""
Factories for the Phase 3 API tests. Products and categories are built directly, never through
the importer, so these tests do not depend on the product fixtures.
"""

import uuid
from decimal import Decimal

from django.core.cache import cache
from django.utils import timezone

from apps.accounts.models import User, UserStatus
from apps.accounts.services.authentication import issue_tokens_for_user
from product.store.models import Category, City, Country, Order, OrderItem, Product, ProductImage


def make_category(name, **extra):
    return Category.objects.create(name=name, **extra)


def make_product(name='عسل سدر', regular='100.00', sale=None, categories=(), primary=None, **extra):
    extra.setdefault('primary_category', primary or (categories[0] if categories else None))
    product = Product.objects.create(
        name=name,
        regular_price=Decimal(regular),
        sale_price=Decimal(sale) if sale is not None else None,
        **extra,
    )
    if categories:
        product.categories.set(categories)
    return product


def add_image(product, name='products/src/abc.webp', alt=''):
    """
    A ProductImage row with pre-filled rendition metadata, so no file is rendered in API tests.
    """
    image = ProductImage(product=product, alt=alt, renditions={
        'source': name, 'width': 800, 'height': 600, 'checksum': 'x',
        'renditions': {'320': 'products/src/r/abc-320.webp', '640': 'products/src/r/abc-640.webp'},
    })
    image.image.name = name
    ProductImage.objects.bulk_create([image])  # bypasses save(), so refresh_renditions never opens the file
    return image


def egypt():
    return Country.objects.get(iso2='EG')


def giza():
    return City.objects.get(country__iso2='EG', name_en='Giza')


def make_user(email='shopper@example.com', phone='+12025550123', **extra):
    return User.objects.create_user(
        email=email, phone=phone, password='Password123!', status=UserStatus.ACTIVE,
        phone_verified_at=timezone.now(), **extra,
    )


def bearer(user):
    return {'HTTP_AUTHORIZATION': f'Bearer {issue_tokens_for_user(user)["access"]}'}


def order_body(items, **overrides):
    body = {
        'idempotency_key': str(uuid.uuid4()),
        'customer_name': 'أحمد علي',
        'phone': '01012345678',
        'country': 'EG',
        'city': str(giza().pk),
        'address': 'شارع الهرم، عمارة 5',
        'notes': '',
        'items': [{'product_id': str(product.pk), 'quantity': quantity} for product, quantity in items],
    }
    body.update(overrides)
    return body


def make_delivered_order(user, product, status=Order.Status.DELIVERED):
    order = Order.objects.create(
        idempotency_key=uuid.uuid4(), user=user, customer_name='x', phone='+201012345678',
        country=egypt(), country_name='مصر', city=giza(), city_name='الجيزة', address='x', status=status,
    )
    OrderItem.objects.create(
        order=order, product=product, name_snapshot=product.name, unit_price=product.price,
        regular_price_snapshot=product.regular_price, quantity=1, line_total=product.price,
    )
    return order


class ClearCacheMixin:
    """
    Throttle history and the search cache live in the default cache; start every test empty.
    """

    def setUp(self):
        super().setUp()
        cache.clear()
        self.addCleanup(cache.clear)
