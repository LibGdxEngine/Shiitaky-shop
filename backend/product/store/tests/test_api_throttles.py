"""
Integration tests for the storefront throttling model (plan Phase 3 "Throttling model").

The store login endpoint lands in Phase 4, so the login throttles are exercised on a minimal
POST view here; the classes are the ones Phase 4 wires in.
"""

from django.test import TestCase, override_settings
from django.urls import path
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from product.store.tests.factories import ClearCacheMixin, make_product
from product.store.tests.utils import NoEnqueueMixin
from product.store.throttles import (
    StoreLoginEmailGlobalThrottle,
    StoreLoginIdentifierThrottle,
    StoreLoginIPThrottle,
)

SECRET = 'internal-test-secret'
SEARCH = '/api/product/store/products/search/'
QUOTE = '/api/product/store/cart/quote/'


class LoginProbeView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [StoreLoginIPThrottle, StoreLoginIdentifierThrottle, StoreLoginEmailGlobalThrottle]

    def post(self, request):
        return Response({'ok': True})


urlpatterns = [path('login-probe/', LoginProbeView.as_view())]


@override_settings(ROOT_URLCONF=__name__, INTERNAL_API_SECRET=SECRET)
class LoginThrottleTests(ClearCacheMixin, TestCase):
    def login(self, email, **extra):
        return self.client.post('/login-probe/', {'email': email}, content_type='application/json', **extra)

    def test_different_emails_from_one_address_are_not_throttled_together(self):
        for index in range(6):
            self.assertEqual(self.login(f'user{index}@example.com').status_code, 200)

    def test_sixth_try_for_same_email_and_ip_is_throttled(self):
        for _ in range(5):
            self.assertEqual(self.login('Victim@Example.com ').status_code, 200)
        self.assertEqual(self.login('victim@example.com').status_code, 429)
        # The owner on another IP is not locked out.
        self.assertEqual(self.login('victim@example.com', REMOTE_ADDR='10.1.1.1').status_code, 200)

    def test_secret_without_client_ip_is_still_throttled_per_identifier(self):
        headers = {'HTTP_X_STOREFRONT_INTERNAL': SECRET}
        for _ in range(5):
            self.assertEqual(self.login('victim@example.com', **headers).status_code, 200)
        self.assertEqual(self.login('victim@example.com', **headers).status_code, 429)

    def test_login_is_never_isr_exempt(self):
        headers = {'HTTP_X_STOREFRONT_INTERNAL': SECRET, 'HTTP_X_STOREFRONT_PURPOSE': 'isr',
                   'HTTP_X_STOREFRONT_CLIENT_IP': '203.0.113.9'}
        for _ in range(5):
            self.login('victim@example.com', **headers)
        self.assertEqual(self.login('victim@example.com', **headers).status_code, 429)


@override_settings(INTERNAL_API_SECRET=SECRET)
class StorefrontThrottleTests(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def setUp(self):
        super().setUp()
        make_product('عسل سدر')

    def search(self, **headers):
        return self.client.get(SEARCH, {'q': 'عسل'}, **headers)

    def test_forged_client_ip_without_secret_is_ignored(self):
        for index in range(60):
            self.assertEqual(self.search(HTTP_X_STOREFRONT_CLIENT_IP=f'198.51.100.{index}').status_code, 200)
        self.assertEqual(self.search(HTTP_X_STOREFRONT_CLIENT_IP='198.51.100.250').status_code, 429)

    def test_forwarded_client_ip_with_secret_is_the_throttle_key(self):
        headers = {'HTTP_X_STOREFRONT_INTERNAL': SECRET}
        for _ in range(60):
            self.assertEqual(self.search(HTTP_X_STOREFRONT_CLIENT_IP='203.0.113.1', **headers).status_code, 200)
        self.assertEqual(self.search(HTTP_X_STOREFRONT_CLIENT_IP='203.0.113.1', **headers).status_code, 429)
        self.assertEqual(self.search(HTTP_X_STOREFRONT_CLIENT_IP='203.0.113.2', **headers).status_code, 200)

    def test_secret_without_client_ip_uses_the_shared_noip_bucket(self):
        headers = {'HTTP_X_STOREFRONT_INTERNAL': SECRET}
        with self.assertLogs('product.store.throttles', 'WARNING') as logs:
            # Past the 60/min search rate: these count in the 120/min internal bucket instead.
            for index in range(120):
                self.assertEqual(self.search(**headers).status_code, 200, index)
        self.assertTrue(all('throttle.internal_noip' in line for line in logs.output))
        response = self.search(**headers)
        self.assertEqual(response.status_code, 429)
        self.assertIn('Retry-After', response)

    def test_isr_get_is_exempt_but_post_with_same_headers_is_not(self):
        headers = {
            'HTTP_X_STOREFRONT_INTERNAL': SECRET, 'HTTP_X_STOREFRONT_PURPOSE': 'isr',
            'HTTP_X_STOREFRONT_CLIENT_IP': '203.0.113.7',
        }
        for _ in range(70):
            self.assertEqual(self.search(**headers).status_code, 200)
        for _ in range(60):
            response = self.client.post(QUOTE, {'items': []}, content_type='application/json', **headers)
            self.assertEqual(response.status_code, 200)
        response = self.client.post(QUOTE, {'items': []}, content_type='application/json', **headers)
        self.assertEqual(response.status_code, 429)

    def test_isr_marker_without_secret_is_not_exempt(self):
        for _ in range(60):
            self.search(HTTP_X_STOREFRONT_PURPOSE='isr')
        self.assertEqual(self.search(HTTP_X_STOREFRONT_PURPOSE='isr').status_code, 429)

    def test_wrong_secret_is_not_trusted(self):
        headers = {'HTTP_X_STOREFRONT_INTERNAL': 'nope', 'HTTP_X_STOREFRONT_PURPOSE': 'isr'}
        for index in range(60):
            self.search(HTTP_X_STOREFRONT_CLIENT_IP=f'203.0.113.{index}', **headers)
        self.assertEqual(self.search(HTTP_X_STOREFRONT_CLIENT_IP='203.0.113.200', **headers).status_code, 429)
