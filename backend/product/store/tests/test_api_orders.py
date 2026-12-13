import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from django.db import IntegrityError
from django.test import TestCase, override_settings
from kombu.exceptions import OperationalError
from rest_framework_simplejwt.tokens import AccessToken

from product.store import checkout
from product.store.models import City, Order, StoreSettings
from product.store.tests.factories import (
    ClearCacheMixin,
    bearer,
    giza,
    make_product,
    make_user,
    order_body,
)
from product.store.tests.utils import NoEnqueueMixin

ORDERS = '/api/product/store/orders/'
QUOTE = '/api/product/store/cart/quote/'
LRI, PDI = '⁦', '⁩'


def decoded_message(whatsapp_url):
    parts = urlsplit(whatsapp_url)
    return parts.netloc + parts.path, parse_qs(parts.query)['text'][0]


class OrderTestBase(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def setUp(self):
        super().setUp()
        StoreSettings.objects.create(whatsapp_number='201026269640')
        self.honey = make_product('عسل سدر', regular='350.00')
        self.matcha = make_product('ماتشا لاتيه', regular='2000.00', sale='1500.00')

    def post(self, body, **extra):
        return self.client.post(ORDERS, body, content_type='application/json', **extra)


class OrderCreateTests(OrderTestBase):
    def test_whatsapp_url_decodes_to_exact_message(self):
        response = self.post(order_body([(self.honey, 2), (self.matcha, 1)], notes='بعد العصر'))
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        reference = data['reference']
        self.assertRegex(reference, r'^SK-[A-HJ-NP-Z2-9]{6}$')
        host, message = decoded_message(data['whatsapp_url'])
        self.assertEqual(host, 'wa.me/201026269640')
        self.assertEqual(message, '\n'.join([
            'طلب جديد من موقع شيتاكي',
            f'رقم الطلب: {LRI}{reference}{PDI}',
            '———',
            '1) عسل سدر × 2 — 350 ج.م = 700 ج.م',
            '2) ماتشا لاتيه × 1 — 1500 ج.م (بدل 2000) = 1500 ج.م',
            '———',
            'الإجمالي: 2200 ج.م  (+ الشحن: يتأكد في مكالمة التأكيد)',
            'الاسم: أحمد علي',
            f'الموبايل: {LRI}+20 10 12345678{PDI}',
            'الدولة/المدينة: مصر — الجيزة',
            'العنوان: شارع الهرم، عمارة 5',
            'ملاحظات: بعد العصر',
            'الدفع: كاش عند الاستلام',
        ]))
        order = Order.objects.get(reference=reference)
        self.assertEqual(order.whatsapp_message, message)
        self.assertEqual(order.phone, '+201012345678')
        self.assertEqual((order.subtotal, order.total), (Decimal('2200.00'), Decimal('2200.00')))
        self.assertEqual(order.items.count(), 2)
        self.assertIsNone(order.user)
        self.assertEqual(order.email, '')
        self.assertEqual(len(order.ip_hash), 64)

    def test_tampered_price_is_ignored(self):
        body = order_body([(self.honey, 1)])
        body['items'][0]['price'] = '1.00'
        body['total'] = '1.00'
        data = self.post(body).json()
        self.assertEqual(data['total'], '350.00')
        self.assertEqual(data['items'][0]['unit_price'], '350.00')

    def test_shipping_fee_is_added_and_named(self):
        StoreSettings.objects.filter(pk=1).update(shipping_fee=Decimal('50.00'))
        data = self.post(order_body([(self.honey, 1)])).json()
        self.assertEqual((data['shipping_fee'], data['total']), ('50.00', '400.00'))
        self.assertIn('الإجمالي: 400 ج.م  (شامل الشحن: 50 ج.م)', decoded_message(data['whatsapp_url'])[1])

    def test_city_fee_overrides_the_default(self):
        StoreSettings.objects.filter(pk=1).update(shipping_fee=Decimal('50.00'))
        City.objects.filter(pk=giza().pk).update(shipping_fee=Decimal('80.00'))
        data = self.post(order_body([(self.honey, 1)])).json()
        self.assertEqual((data['shipping_fee'], data['shipping_waived'], data['total']), ('80.00', False, '430.00'))

    def test_free_shipping_at_the_threshold(self):
        StoreSettings.objects.filter(pk=1).update(shipping_fee=Decimal('50.00'))
        data = self.post(order_body([(self.matcha, 1)])).json()  # subtotal is exactly 1500
        self.assertEqual((data['shipping_fee'], data['shipping_waived'], data['total']), ('0.00', True, '1500.00'))
        self.assertIn('الإجمالي: 1500 ج.م  (الشحن مجاني)', decoded_message(data['whatsapp_url'])[1])
        self.assertTrue(Order.objects.get(reference=data['reference']).shipping_waived)

    def test_threshold_can_be_turned_off(self):
        StoreSettings.objects.filter(pk=1).update(shipping_fee=Decimal('50.00'), free_shipping_threshold=None)
        data = self.post(order_body([(self.matcha, 1)])).json()
        self.assertEqual((data['shipping_fee'], data['shipping_waived'], data['total']), ('50.00', False, '1550.00'))

    def test_city_of_another_country_is_rejected(self):
        riyadh = City.objects.get(country__iso2='SA', name_en='Riyadh')
        response = self.post(order_body([(self.honey, 1)], city=str(riyadh.pk)))
        self.assertEqual(response.status_code, 400)
        self.assertIn('city', response.json()['error']['fields'])

    def test_inactive_country_is_rejected(self):
        response = self.post(order_body([(self.honey, 1)], country='SA'))
        self.assertEqual(response.status_code, 400)
        self.assertIn('country', response.json()['error']['fields'])

    def test_invalid_egyptian_mobile_is_rejected(self):
        for phone in ('0101234', '0221234567', 'abc'):
            with self.subTest(phone=phone):
                response = self.post(order_body([(self.honey, 1)], phone=phone))
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()['error']['code'], 'validation_error')
                self.assertIn('phone', response.json()['error']['fields'])

    def test_honeypot_is_rejected(self):
        response = self.post(order_body([(self.honey, 1)], website='http://spam.example'))
        self.assertEqual(response.status_code, 400)
        self.assertIn('website', response.json()['error']['fields'])
        self.assertFalse(Order.objects.exists())

    def test_empty_cart(self):
        response = self.post(order_body([]))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['code'], 'cart_empty')

    def test_unavailable_product_fails_whole_order(self):
        hidden = make_product('مخفي', is_active=False)
        out = make_product('نفد', in_stock=False)
        response = self.post(order_body([(self.honey, 1), (hidden, 1), (out, 1)]))
        self.assertEqual(response.status_code, 400)
        error = response.json()['error']
        self.assertEqual(error['code'], 'product_unavailable')
        self.assertEqual(set(error['fields']), {'items.1', 'items.2'})
        self.assertFalse(Order.objects.exists())

    def test_quantity_above_order_max_items_is_rejected(self):
        response = self.post(order_body([(self.honey, 21)]))
        self.assertEqual(response.status_code, 400)
        self.assertIn('items.0.quantity', response.json()['error']['fields'])

    def test_valid_jwt_links_user_and_adds_email(self):
        user = make_user(email='buyer@example.com')
        response = self.post(order_body([(self.honey, 1)], save_to_profile=True), **bearer(user))
        self.assertEqual(response.status_code, 201)
        order = Order.objects.get()
        self.assertEqual(order.user, user)
        self.assertEqual(order.email, 'buyer@example.com')
        self.assertIn(f'الإيميل: {LRI}buyer@example.com{PDI}', decoded_message(response.json()['whatsapp_url'])[1])
        self.assertEqual(user.customer_profile.mobile, '+201012345678')
        self.assertEqual(user.customer_profile.city, giza())

    def test_expired_jwt_still_creates_a_guest_order(self):
        user = make_user()
        token = AccessToken.for_user(user)
        token.set_exp(lifetime=-timedelta(minutes=5))
        response = self.post(order_body([(self.honey, 1)]), HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIsNone(Order.objects.get().user)

    def test_long_carts_collapse_after_eight_lines(self):
        # Intentionally changed with the Phase 4 length guarantee: at most 8 item lines are shown,
        # and fewer when 8 Arabic lines alone would push the URL past 2000 characters (the fixed
        # text already encodes to ~1430), so the test no longer pins exactly 8.
        StoreSettings.objects.filter(pk=1).update(order_max_items=50)
        products = [make_product(f'منتج طبيعي ممتاز رقم {index}', regular='10.00') for index in range(14)]
        data = self.post(order_body([(product, 1) for product in products])).json()
        self.assertLessEqual(len(data['whatsapp_url']), 2000)
        message = decoded_message(data['whatsapp_url'])[1]
        lines = message.split('\n')
        shown = sum(1 for index in range(1, 15) if f'{index}) منتج طبيعي ممتاز رقم {index - 1} × 1 — 10 ج.م = 10 ج.م' in lines)
        self.assertTrue(1 <= shown <= 8, shown)
        self.assertNotIn(f'{shown + 1}) ', message)
        self.assertIn(
            f'+ {14 - shown} منتجات أخرى (التفاصيل محفوظة في الطلب {LRI}{data["reference"]}{PDI})', message,
        )
        self.assertIn('الإجمالي: 140 ج.م', message)
        self.assertEqual(Order.objects.get().items.count(), 14)

    def test_short_carts_are_not_collapsed(self):
        data = self.post(order_body([(self.honey, 1), (self.matcha, 1)])).json()
        message = decoded_message(data['whatsapp_url'])[1]
        self.assertIn('2) ماتشا لاتيه', message)
        self.assertNotIn('منتجات أخرى', message)

    def test_long_arabic_cart_url_never_exceeds_2000_characters(self):
        StoreSettings.objects.filter(pk=1).update(order_max_items=50)
        long_name = 'عسل سدر جبلي طبيعي خام من جبال اليمن معبأ يدويا في برطمان زجاج فاخر ' * 3
        products = [make_product(f'{long_name}{index}', regular='10.00') for index in range(20)]
        body = order_body(
            [(product, 1) for product in products],
            customer_name='عبد الرحمن محمد عبد العزيز الشرقاوي',
            address='شارع التحرير المتفرع من ميدان الجيزة بجوار مسجد الاستقامة الدور الرابع شقة ١٢ ' * 6,
            notes='من فضلك اتصل قبل التوصيل بساعة والتسليم بعد العصر في أي يوم ما عدا الجمعة ' * 6,
        )
        data = self.post(body).json()
        self.assertLessEqual(len(data['whatsapp_url']), 2000)
        message = decoded_message(data['whatsapp_url'])[1]
        order = Order.objects.get()
        self.assertIn(f'رقم الطلب: {LRI}{data["reference"]}{PDI}', message)
        self.assertIn(f'الإجمالي: {int(order.total)} ج.م', message)
        self.assertIn('الاسم: عبد الرحمن محمد عبد العزيز الشرقاوي', message)
        self.assertIn('الموبايل: ', message)
        self.assertIn('+20 10 12345678', message)
        self.assertIn('…', message)
        self.assertEqual(order.items.count(), 20)
        self.assertEqual(order.address, body['address'].strip())


class OrderIdempotencyTests(OrderTestBase):
    def test_same_key_twice_returns_same_reference_and_one_order(self):
        body = order_body([(self.honey, 1)])
        first = self.post(body)
        second = self.post(body)
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.json(), second.json())
        self.assertEqual(Order.objects.count(), 1)

    def test_same_key_with_changed_body_is_a_conflict(self):
        body = order_body([(self.honey, 1)])
        reference = self.post(body).json()['reference']
        body['items'][0]['quantity'] = 2
        response = self.post(body)
        self.assertEqual(response.status_code, 409)
        error = response.json()['error']
        self.assertEqual(error['code'], 'idempotency_conflict')
        self.assertEqual(error['context'], {'reference': reference})
        self.assertEqual(Order.objects.count(), 1)

    def test_same_key_and_body_from_another_ip_returns_the_order(self):
        body = order_body([(self.honey, 1)])
        reference = self.post(body, REMOTE_ADDR='10.0.0.1').json()['reference']
        response = self.post(body, REMOTE_ADDR='10.0.0.2')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['reference'], reference)

    def test_whitespace_and_item_order_do_not_change_the_hash(self):
        body = order_body([(self.honey, 1), (self.matcha, 1)])
        reference = self.post(body).json()['reference']
        body['items'].reverse()
        body['customer_name'] = f'  {body["customer_name"]} '
        response = self.post(body)
        self.assertEqual((response.status_code, response.json()['reference']), (200, reference))

    def test_concurrent_insert_race_returns_the_winner(self):
        body = order_body([(self.honey, 1)])
        winner = self.post(body).json()['reference']
        real_find = checkout.find_order
        # The loser's first lookup misses the winner, so its insert hits the unique key.
        with mock.patch('product.store.checkout.find_order', side_effect=[None, real_find(body['idempotency_key'])]), \
                mock.patch('product.store.checkout.place_order', wraps=checkout.place_order) as place:
            response = self.post(body)
        place.assert_called_once()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['reference'], winner)
        self.assertEqual(Order.objects.count(), 1)

    def test_integrity_error_without_winner_is_not_swallowed(self):
        with mock.patch('product.store.checkout.place_order', side_effect=IntegrityError('boom')):
            with self.assertRaises(IntegrityError):
                self.post(order_body([(self.honey, 1)]))

    def test_reference_collision_is_retried_with_a_fresh_reference(self):
        real_place = checkout.place_order
        collision = IntegrityError('UNIQUE constraint failed: store_order.reference')
        calls = []

        def flaky(*args, **kwargs):
            calls.append(1)
            if len(calls) == 1:
                raise collision
            return real_place(*args, **kwargs)

        with mock.patch('product.store.checkout.place_order', side_effect=flaky):
            response = self.post(order_body([(self.honey, 1)]))
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(len(calls), 2)
        self.assertEqual(Order.objects.count(), 1)

    def test_reference_collisions_give_up_after_three_attempts(self):
        collision = IntegrityError('UNIQUE constraint failed: store_order.reference')
        with mock.patch('product.store.checkout.place_order', side_effect=collision) as place:
            with self.assertRaises(IntegrityError):
                self.post(order_body([(self.honey, 1)]))
        self.assertEqual(place.call_count, 3)

    def test_maximum_length_fields_keep_url_within_2000_with_reference_total_and_phone(self):
        StoreSettings.objects.filter(pk=1).update(order_max_items=50)
        email = f'{"a" * 64}@{"b" * 63}.{"c" * 63}.{"d" * 57}.com'
        self.assertEqual(len(email), 254)
        user = make_user(email=email)
        long_name = 'عسل سدر جبلي طبيعي خام من جبال اليمن معبأ يدويا في برطمان زجاج فاخر ' * 3
        products = [make_product(f'{long_name}{index}', regular='10.00') for index in range(30)]
        body = order_body(
            [(product, 1) for product in products],
            customer_name='ع' * 120,
            address='ش' * 500,
            notes='م' * 500,
        )
        response = self.post(body, **bearer(user))
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertLessEqual(len(data['whatsapp_url']), 2000)
        message = decoded_message(data['whatsapp_url'])[1]
        self.assertIn(f'رقم الطلب: {LRI}{data["reference"]}{PDI}', message)
        self.assertIn('الإجمالي: 300 ج.م', message)
        self.assertIn('+20 10 12345678', message)
        self.assertEqual(Order.objects.get().items.count(), 30)


class OrderThrottleTests(OrderTestBase):
    def test_thirty_first_order_per_ip_is_throttled(self):
        for index in range(30):
            body = order_body([(self.honey, 1)], phone=f'010{index:08d}')
            self.assertEqual(self.post(body).status_code, 201, index)
        response = self.post(order_body([(self.honey, 1)], phone='01199999999'))
        self.assertEqual(response.status_code, 429)
        # Another client IP is not affected.
        self.assertEqual(self.post(order_body([(self.honey, 1)]), REMOTE_ADDR='10.9.9.9').status_code, 201)

    def test_sixth_order_per_phone_is_throttled_across_ips(self):
        for index in range(5):
            self.assertEqual(self.post(order_body([(self.honey, 1)]), REMOTE_ADDR=f'10.0.0.{index}').status_code, 201)
        # Same number, written in international form, from a new IP.
        response = self.post(order_body([(self.honey, 1)], phone='+20 10 1234 5678'), REMOTE_ADDR='10.0.1.1')
        self.assertEqual(response.status_code, 429)


@override_settings(STORE_ORDER_NOTIFY_EMAIL='shop@example.com', STOREFRONT_URL='https://shop.example')
class OrderNotificationTests(OrderTestBase):
    @mock.patch('apps.notifications.tasks.send_email.delay')
    def test_staff_email_carries_no_customer_data(self, delay):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.post(order_body([(self.honey, 2)]))
        order = Order.objects.get()
        delay.assert_called_once()
        args, kwargs = delay.call_args
        self.assertEqual(args[0], 'shop@example.com')
        self.assertEqual(kwargs['idempotency_key'], f'order-notify-{order.pk}')
        self.assertIn(response.json()['reference'], args[2])
        self.assertIn(f'https://shop.example/admin/store/order/{order.pk}/change/', args[2])
        for private in ('أحمد', '1012345678', 'الهرم'):
            self.assertNotIn(private, ' '.join(map(str, args)))

    @mock.patch('apps.notifications.tasks.send_email.delay', side_effect=OperationalError('broker down'))
    def test_broker_down_still_returns_201_and_logs(self, delay):
        with self.assertLogs('product.store.revalidation', 'WARNING') as logs, \
                self.captureOnCommitCallbacks(execute=True):
            response = self.post(order_body([(self.honey, 1)]))
        self.assertEqual(response.status_code, 201)
        delay.assert_called_once()
        self.assertTrue(any('order.notify_enqueue_failed' in line for line in logs.output))
        self.assertEqual(Order.objects.count(), 1)


@override_settings(
    WHATSAPP_ORDER_TEMPLATE='order_confirmation',
    HIREAGENTS_CONNECTIONS={'support': {'channel_id': '101', 'api_key': 'k'}},
)
class OrderConfirmationTests(OrderTestBase):
    @mock.patch('product.store.tasks.send_order_confirmation.delay')
    def test_placing_an_order_queues_one_confirmation(self, delay):
        with self.captureOnCommitCallbacks(execute=True):
            body = order_body([(self.honey, 2)])
            self.assertEqual(self.post(body).status_code, 201)
            self.assertEqual(self.post(body).status_code, 200)  # replay
        order = Order.objects.get()
        delay.assert_called_once_with(str(order.pk))

    @override_settings(WHATSAPP_ORDER_TEMPLATE='')
    @mock.patch('product.store.tasks.send_order_confirmation.delay')
    def test_no_template_queues_nothing(self, delay):
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.post(order_body([(self.honey, 1)])).status_code, 201)
        delay.assert_not_called()

    @mock.patch('apps.messaging.services.send_whatsapp_template')
    def test_task_sends_template_with_order_params(self, send):
        from product.store.tasks import send_order_confirmation

        with self.captureOnCommitCallbacks(execute=False):
            self.assertEqual(self.post(order_body([(self.honey, 2)])).status_code, 201)
        order = Order.objects.get()
        self.assertTrue(send_order_confirmation.apply(args=[str(order.pk)]).get())
        self.assertTrue(send_order_confirmation.apply(args=[str(order.pk)]).get())
        send.assert_called_once()
        kwargs = send.call_args.kwargs
        self.assertEqual(kwargs['to'], '+201012345678')
        self.assertEqual(kwargs['template_name'], 'order_confirmation')
        self.assertEqual(kwargs['connection_name'], 'support')
        self.assertEqual(kwargs['params'][:2], ['أحمد علي', order.reference])
        self.assertEqual(kwargs['idempotency_key'], f'order-{order.pk}-confirmation')


class CartQuoteTests(OrderTestBase):
    def quote(self, items, **extra):
        return self.client.post(QUOTE, {'items': items}, content_type='application/json', **extra)

    def test_quote_reflects_current_admin_price(self):
        self.honey.regular_price = Decimal('420.00')
        self.honey.save()
        data = self.quote([{'product_id': str(self.honey.pk), 'quantity': 2, 'price': '1'}]).json()
        self.assertEqual(data['items'][0]['price'], '420.00')
        self.assertEqual((data['subtotal'], data['total']), ('840.00', '840.00'))

    def test_inactive_unknown_and_out_of_stock_are_flagged(self):
        hidden = make_product('مخفي', is_active=False)
        out = make_product('نفد', in_stock=False)
        unknown = uuid.uuid4()
        data = self.quote([
            {'product_id': str(self.matcha.pk), 'quantity': 1},
            {'product_id': str(hidden.pk), 'quantity': 1},
            {'product_id': str(out.pk), 'quantity': 1},
            {'product_id': str(unknown), 'quantity': 1},
        ]).json()
        self.assertEqual([line['available'] for line in data['items']], [True, False, False, False])
        self.assertTrue(data['items'][0]['on_sale'])
        self.assertIsNone(data['items'][1]['name'])
        self.assertEqual(data['subtotal'], '1500.00')

    def test_quote_is_throttled(self):
        for _ in range(60):
            self.assertEqual(self.quote([]).status_code, 200)
        self.assertEqual(self.quote([]).status_code, 429)

    def test_quote_prices_shipping_by_city_and_matches_the_order(self):
        StoreSettings.objects.filter(pk=1).update(shipping_fee=Decimal('50.00'))
        City.objects.filter(pk=giza().pk).update(shipping_fee=Decimal('80.00'))
        items = [{'product_id': str(self.honey.pk), 'quantity': 1}]
        default = self.quote(items).json()
        self.assertEqual((default['shipping_fee'], default['total']), ('50.00', '400.00'))
        self.assertEqual(
            (default['free_shipping_threshold'], default['free_shipping_remaining']), ('1500.00', '1150.00'),
        )
        quoted = self.client.post(
            QUOTE, {'items': items, 'city': str(giza().pk)}, content_type='application/json',
        ).json()
        ordered = self.post(order_body([(self.honey, 1)])).json()
        self.assertEqual((quoted['shipping_fee'], quoted['total']), ('80.00', '430.00'))
        self.assertEqual((ordered['shipping_fee'], ordered['total']), (quoted['shipping_fee'], quoted['total']))

    def test_quote_waives_shipping_above_the_threshold(self):
        StoreSettings.objects.filter(pk=1).update(shipping_fee=Decimal('50.00'))
        below = self.quote([{'product_id': str(self.honey.pk), 'quantity': 4}]).json()  # 1400
        above = self.quote([{'product_id': str(self.honey.pk), 'quantity': 5}]).json()  # 1750
        self.assertEqual((below['shipping_fee'], below['shipping_waived'], below['free_shipping_remaining']),
                         ('50.00', False, '100.00'))
        self.assertEqual((above['shipping_fee'], above['shipping_waived'], above['free_shipping_remaining']),
                         ('0.00', True, '0.00'))

    def test_quote_with_unknown_city_uses_the_default_fee(self):
        StoreSettings.objects.filter(pk=1).update(shipping_fee=Decimal('50.00'), free_shipping_threshold=None)
        data = self.client.post(
            QUOTE, {'items': [{'product_id': str(self.honey.pk), 'quantity': 1}], 'city': str(uuid.uuid4())},
            content_type='application/json',
        ).json()
        self.assertEqual((data['shipping_fee'], data['free_shipping_remaining']), ('50.00', None))
