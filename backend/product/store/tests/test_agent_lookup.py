import uuid
from decimal import Decimal

from django.test import TestCase, override_settings

from product.store.models import Order, OrderItem
from product.store.tests.factories import ClearCacheMixin, egypt, giza

LOOKUP = '/api/product/store/agent/customer-lookup/'
TOKEN = 'lookup-test-token'


def make_order(phone='+201012345678', name='أحمد علي', status=Order.Status.SHIPPED):
    order = Order.objects.create(
        idempotency_key=uuid.uuid4(), customer_name=name, phone=phone, email='private@example.com',
        country=egypt(), country_name='مصر', city=giza(), city_name='الجيزة', address='شارع الهرم، عمارة 5',
        status=status, subtotal=Decimal('700'), total=Decimal('750'),
    )
    OrderItem.objects.create(
        order=order, name_snapshot='عسل سدر', unit_price=Decimal('350'),
        regular_price_snapshot=Decimal('350'), quantity=2, line_total=Decimal('700'),
    )
    return order


@override_settings(MUDRIK_LOOKUP_TOKEN=TOKEN)
class CustomerLookupTests(ClearCacheMixin, TestCase):
    def get(self, phone, **extra):
        return self.client.get(LOOKUP, {'phone': phone}, **extra)

    def test_missing_or_wrong_token_is_rejected(self):
        make_order()
        self.assertEqual(self.get('01012345678').status_code, 401)
        self.assertEqual(self.get('01012345678', HTTP_X_API_KEY='wrong').status_code, 401)

    @override_settings(MUDRIK_LOOKUP_TOKEN='')
    def test_disabled_without_configured_token(self):
        make_order()
        self.assertEqual(self.get('01012345678', HTTP_X_API_KEY='').status_code, 404)

    def test_unknown_phone_is_404(self):
        response = self.get('01099999999', HTTP_X_API_KEY=TOKEN)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['error']['code'], 'not_found')

    def test_invalid_phone_is_400(self):
        response = self.get('abc', HTTP_X_API_KEY=TOKEN)
        self.assertEqual(response.status_code, 400)

    def test_local_format_finds_orders_without_private_fields(self):
        make_order()
        response = self.client.get(LOOKUP, {'phone': '01012345678', 'token': TOKEN})
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['phone'], '+201012345678')
        self.assertEqual(data['name'], 'أحمد علي')
        self.assertEqual(len(data['orders']), 1)
        order = data['orders'][0]
        self.assertEqual(order['status'], 'shipped')
        self.assertEqual(order['total'], '750')
        self.assertEqual(order['items'], [{'name': 'عسل سدر', 'quantity': 2}])
        body = response.content.decode()
        self.assertNotIn('الهرم', body)
        self.assertNotIn('private@example.com', body)

    def test_returns_at_most_five_newest_orders(self):
        for _ in range(7):
            make_order()
        response = self.get('+20 10 1234 5678', HTTP_X_API_KEY=TOKEN)
        self.assertEqual(len(response.json()['orders']), 5)

    def test_international_number_with_encoded_or_lost_plus(self):
        make_order()
        for query in ('phone=%2B201012345678', 'phone=+201012345678', 'phone=201012345678'):
            with self.subTest(query=query):
                response = self.client.get(f'{LOOKUP}?{query}&token={TOKEN}')
                self.assertEqual(response.status_code, 200, response.content)
                self.assertEqual(response.json()['phone'], '+201012345678')
