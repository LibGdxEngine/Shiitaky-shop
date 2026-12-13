"""
Cart quotes and WhatsApp order placement. Prices always come from the database; the client's
numbers are never read.
"""

import hashlib
import json
import logging
from decimal import Decimal

import phonenumbers
from django.conf import settings
from django.db import transaction
from django.urls import reverse
from rest_framework.exceptions import ValidationError

from product.store import whatsapp
from product.store.models import City, Country, CustomerProfile, Order, OrderItem, Product, StoreSettings
from product.store.revalidation import safe_delay
from product.store.serializers import media_url

logger = logging.getLogger(__name__)

MOBILE_TYPES = {phonenumbers.PhoneNumberType.MOBILE, phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE}


class CheckoutError(Exception):
    def __init__(self, code, message, *, status=400, fields=None, context=None):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status
        self.fields, self.context = fields or {}, context


# --- Quote ---------------------------------------------------------------------------------

def _thumb(product):
    images = list(product.images.all())
    if not images:
        return None
    renditions = (images[0].renditions or {}).get('renditions') or {}
    return media_url(renditions.get('320') or images[0].image.name)


def shipping_for(subtotal, city, store):
    """
    The one place shipping is priced, so a quote and the saved order always agree.
    Returns ``(fee, waived)``: the city's fee or the store default, zero at the free-shipping threshold.
    """
    fee = store.shipping_fee if city is None or city.shipping_fee is None else city.shipping_fee
    threshold = store.free_shipping_threshold
    if threshold is not None and subtotal > 0 and subtotal >= threshold:
        return Decimal('0'), fee > 0
    return fee, False


def quote(items, city_id=None):
    store = StoreSettings.get_solo()
    city = City.objects.filter(pk=city_id, is_active=True).first() if city_id else None
    ids = [item['product_id'] for item in items]
    products = Product.objects.prefetch_related('images').in_bulk(ids)
    lines, subtotal = [], Decimal('0')
    for item in items:
        product = products.get(item['product_id'])
        quantity = item['quantity']
        if product is None or not product.is_active:
            lines.append({
                'product_id': item['product_id'], 'available': False, 'quantity': quantity, 'slug': None,
                'name': None, 'price': None, 'regular_price': None, 'on_sale': False, 'in_stock': False,
                'line_total': Decimal('0'), 'thumb': None,
            })
            continue
        available = product.in_stock
        line_total = product.price * quantity if available else Decimal('0')
        subtotal += line_total
        lines.append({
            'product_id': product.pk, 'available': available, 'quantity': quantity, 'slug': product.slug,
            'name': product.name, 'price': product.price, 'regular_price': product.regular_price,
            'on_sale': product.on_sale, 'in_stock': product.in_stock, 'line_total': line_total,
            'thumb': _thumb(product),
        })
    fee, waived = shipping_for(subtotal, city, store)
    threshold = store.free_shipping_threshold
    return {
        'items': lines, 'subtotal': subtotal, 'shipping_fee': fee, 'shipping_waived': waived,
        'total': subtotal + fee,
        'free_shipping_threshold': threshold,
        'free_shipping_remaining': None if threshold is None else max(threshold - subtotal, Decimal('0')),
    }


# --- Orders --------------------------------------------------------------------------------

def resolve_customer(data):
    """
    Validates the country/city pair and the mobile number; returns ``(country, city, e164)``.
    """
    errors = {}
    country = Country.objects.filter(iso2=data['country'].strip().upper(), is_active=True).first()
    city = None
    if country is None:
        errors['country'] = ['Select an available country.']
    else:
        city = City.objects.filter(pk=data['city'], country=country, is_active=True).first()
        if city is None:
            errors['city'] = ['Select a city in the chosen country.']

    phone = None
    try:
        parsed = phonenumbers.parse(data['phone'].strip(), country.iso2 if country else 'EG')
        if phonenumbers.is_valid_number(parsed) and phonenumbers.number_type(parsed) in MOBILE_TYPES:
            phone = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException:
        pass
    if phone is None:
        errors['phone'] = ['Enter a valid mobile number.']

    if errors:
        raise ValidationError(errors)
    return country, city, phone


def merge_lines(items, max_quantity):
    """
    Sums repeated products, keeping first-seen order and each product's first index for errors.
    """
    merged = {}
    for index, item in enumerate(items):
        line = merged.setdefault(item['product_id'], {'index': index, 'quantity': 0})
        line['quantity'] += item['quantity']
    errors = {
        f'items.{line["index"]}.quantity': [f'Ensure this value is less than or equal to {max_quantity}.']
        for line in merged.values() if line['quantity'] > max_quantity
    }
    if errors:
        raise ValidationError(errors)
    return merged


def request_hash(data, *, phone, country, city, lines, user):
    """
    sha256 of the normalised body plus the user id. No IP: a Wi-Fi to 4G retry must still match.
    """
    payload = {
        'customer_name': data['customer_name'].strip(),
        'phone': phone,
        'country': country.iso2,
        'city': str(city.pk),
        'address': data['address'].strip(),
        'notes': (data.get('notes') or '').strip(),
        'items': sorted([str(product_id), line['quantity']] for product_id, line in lines.items()),
        'user': str(user.pk) if user else '',
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def find_order(idempotency_key):
    return Order.objects.filter(idempotency_key=idempotency_key).first()


def replay(order, digest):
    """
    The stored result for a retried key, or 409 when the key was reused for a different order.
    """
    if order.request_hash != digest:
        raise CheckoutError(
            'idempotency_conflict', 'This order was already placed with different details.',
            status=409, context={'reference': order.reference},
        )
    return order


def place_order(data, *, phone, country, city, lines, user, digest, ip_hash):
    store = StoreSettings.get_solo()
    products = Product.objects.in_bulk(list(lines))
    unavailable = {
        f'items.{line["index"]}': ['This product is no longer available.']
        for product_id, line in lines.items()
        if not (products.get(product_id) and products[product_id].is_active and products[product_id].in_stock)
    }
    if unavailable:
        raise CheckoutError(
            'product_unavailable', 'Some products are no longer available.', fields=unavailable,
        )

    items = []
    subtotal = Decimal('0')
    for product_id, line in lines.items():
        product = products[product_id]
        line_total = product.price * line['quantity']
        subtotal += line_total
        items.append(OrderItem(
            product=product, name_snapshot=product.name, unit_price=product.price,
            regular_price_snapshot=product.regular_price, quantity=line['quantity'], line_total=line_total,
        ))

    fee, waived = shipping_for(subtotal, city, store)
    with transaction.atomic():
        order = Order(
            idempotency_key=data['idempotency_key'], request_hash=digest, user=user,
            customer_name=data['customer_name'].strip(), phone=phone, email=user.email if user else '',
            country=country, country_name=country.name_ar, city=city, city_name=city.name_ar,
            address=data['address'].strip(), notes=(data.get('notes') or '').strip(),
            subtotal=subtotal, shipping_fee=fee, shipping_waived=waived, total=subtotal + fee,
            ip_hash=ip_hash,
        )
        order.save()
        for item in items:
            item.order = order
        OrderItem.objects.bulk_create(items)
        order.whatsapp_message, _ = whatsapp.compose(order, items, store.whatsapp_number)
        Order.objects.filter(pk=order.pk).update(whatsapp_message=order.whatsapp_message)
        if user and data.get('save_to_profile'):
            CustomerProfile.objects.update_or_create(
                user=user, defaults={'mobile': phone, 'country': country, 'city': city, 'address': order.address},
            )
        item_count = sum(item.quantity for item in items)
        notify_staff(order, item_count=item_count)
        confirm_to_customer(order)
    logger.info('store.order_created', extra={
        'reference': order.reference, 'user_id': str(user.pk) if user else None,
        'item_count': item_count, 'total': str(order.total),
    })
    return order


def order_payload(order):
    store = StoreSettings.get_solo()
    return {
        'reference': order.reference,
        'items': [
            {
                'product_id': item.product_id, 'name': item.name_snapshot, 'unit_price': item.unit_price,
                'regular_price': item.regular_price_snapshot, 'quantity': item.quantity,
                'line_total': item.line_total,
            }
            for item in order.items.all()
        ],
        'subtotal': order.subtotal,
        'shipping_fee': order.shipping_fee,
        'shipping_waived': order.shipping_waived,
        'total': order.total,
        'whatsapp_url': whatsapp.whatsapp_url(store.whatsapp_number, order.whatsapp_message),
    }


def notify_staff(order, *, item_count):
    """
    Emails the shop after commit. Only the reference, count, total and an admin link: no customer data.
    """
    recipient = settings.STORE_ORDER_NOTIFY_EMAIL
    if not recipient:
        return
    admin_link = settings.STOREFRONT_URL.rstrip('/') + reverse('admin:store_order_change', args=[order.pk])
    subject = f'طلب جديد {order.reference}'
    body = (
        f'رقم الطلب: {order.reference}\n'
        f'عدد القطع: {item_count}\n'
        f'الإجمالي: {whatsapp.money(order.total)} {whatsapp.CURRENCY}\n'
        f'التفاصيل: {admin_link}\n'
    )
    order_id = order.pk

    def enqueue():
        from apps.notifications.tasks import send_email

        safe_delay(
            send_email, recipient, subject, body, idempotency_key=f'order-notify-{order_id}',
            failure_event='order.notify_enqueue_failed', log_extra={'order_id': str(order_id)},
        )

    transaction.on_commit(enqueue, robust=True)


def confirm_to_customer(order):
    """
    Queues the WhatsApp order confirmation after commit. The task itself skips when no approved
    template is configured, so this is safe to call unconditionally.
    """
    if not settings.WHATSAPP_ORDER_TEMPLATE:
        return
    order_id = order.pk

    def enqueue():
        from product.store.tasks import send_order_confirmation

        safe_delay(
            send_order_confirmation, str(order_id),
            failure_event='order.confirmation_enqueue_failed', log_extra={'order_id': str(order_id)},
        )

    transaction.on_commit(enqueue, robust=True)
