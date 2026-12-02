import uuid

from django.test import TestCase, override_settings
from django.urls import path
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import VersionedJWTAuthentication
from apps.accounts.models import AuthSession, SocialAccount, User, UserStatus
from apps.accounts.services.authentication import issue_tokens_for_user
from product.store.models import CustomerProfile, Order, StoreSettings, WishlistItem
from product.store.tests.factories import ClearCacheMixin, giza, make_product, make_user, order_body
from product.store.tests.utils import NoEnqueueMixin

ACCOUNT = '/api/product/store/account/'
GENERIC_LOGIN_ERROR = {'code': 'invalid_credentials', 'message': 'الإيميل أو كلمة السر غير صحيحة', 'fields': {}}


def register_body(**overrides):
    body = {
        'first_name': 'منى', 'last_name': 'حسن', 'email': 'mona@example.com', 'password': 'Shiitake2026',
        'mobile': '01012345678', 'country': 'EG', 'city': str(giza().pk), 'address': 'شارع الهرم، عمارة 5',
    }
    body.update(overrides)
    return body


def shopper_headers(user):
    return {'HTTP_AUTHORIZATION': f'Bearer {issue_tokens_for_user(user, allow_phone_onboarding=True)["access"]}'}


class AccountTestBase(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def post(self, url, body=None, **extra):
        return self.client.post(ACCOUNT + url, body or {}, content_type='application/json', **extra)

    def put(self, url, body=None, **extra):
        return self.client.put(ACCOUNT + url, body or {}, content_type='application/json', **extra)

    def register(self, **overrides):
        return self.post('register/', register_body(**overrides))


class RegisterAndLoginTests(AccountTestBase):
    def test_register_then_login_with_email(self):
        response = self.register()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIn('access', response.json())
        user = User.objects.get(email='mona@example.com')
        self.assertEqual(user.status, UserStatus.ACTIVE)
        self.assertIsNone(user.phone)
        self.assertIsNone(user.email_verified_at)
        self.assertEqual(user.customer_profile.mobile, '+201012345678')
        self.assertEqual(user.customer_profile.signup_method, CustomerProfile.SignupMethod.EMAIL)

        profile = self.client.get(ACCOUNT + 'profile/', **shopper_headers(user)).json()
        self.assertTrue(profile['complete'])
        self.assertEqual(profile['country'], 'EG')

        login = self.post('login/', {'email': 'MONA@example.com', 'password': 'Shiitake2026'})
        self.assertEqual(login.status_code, 200, login.content)
        self.assertEqual(login.json()['user']['email'], 'mona@example.com')

    def test_duplicate_email_gets_the_generic_account_unavailable(self):
        self.register()
        response = self.register(email='Mona@Example.com', mobile='01112345678')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['code'], 'account_unavailable')
        self.assertEqual(User.objects.count(), 1)

    def test_mobile_is_not_unique(self):
        self.register()
        self.assertEqual(self.register(email='other@example.com').status_code, 201)

    def test_weak_password_wrong_city_and_bad_mobile_are_rejected(self):
        cases = {
            'password': {'password': 'onlyletters'},
            'city': {'city': str(uuid.uuid4())},
            'mobile': {'mobile': '0223456789'},
        }
        for field, override in cases.items():
            with self.subTest(field=field):
                response = self.register(**override)
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json()['error']['fields'])
        self.assertFalse(User.objects.exists())

    def test_login_with_a_mobile_number_is_the_generic_error(self):
        self.register()
        response = self.post('login/', {'email': '01012345678', 'password': 'Shiitake2026'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], GENERIC_LOGIN_ERROR)

    def test_wrong_password_and_unknown_email_are_identical(self):
        self.register()
        wrong = self.post('login/', {'email': 'mona@example.com', 'password': 'Wrong12345'})
        unknown = self.post('login/', {'email': 'ghost@example.com', 'password': 'Wrong12345'})
        empty = self.post('login/', {})
        for response in (wrong, unknown, empty):
            self.assertEqual((response.status_code, response.content), (wrong.status_code, wrong.content))
        self.assertEqual(wrong.json()['error'], GENERIC_LOGIN_ERROR)

    def test_pending_blocked_and_deletion_pending_users_are_refused(self):
        for index, state in enumerate([UserStatus.PENDING, UserStatus.BLOCKED, UserStatus.DELETION_PENDING]):
            with self.subTest(status=state):
                User.objects.create_user(
                    email=f'user{index}@example.com', phone=f'+20101234567{index}', password='Password123!', status=state,
                )
                response = self.post('login/', {'email': f'user{index}@example.com', 'password': 'Password123!'})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()['error'], GENERIC_LOGIN_ERROR)

    def test_dashboard_user_with_verified_phone_gets_the_full_scope(self):
        make_user(email='owner@example.com')
        response = self.post('login/', {'email': 'owner@example.com', 'password': 'Password123!'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AuthSession.objects.get().scope, 'full')

    def test_sixth_login_for_one_email_and_ip_is_throttled(self):
        for _ in range(5):
            self.post('login/', {'email': 'mona@example.com', 'password': 'Wrong12345'})
        response = self.post('login/', {'email': 'mona@example.com', 'password': 'Wrong12345'})
        self.assertEqual(response.status_code, 429)


class CustomerScopeTests(AccountTestBase):
    def setUp(self):
        super().setUp()
        self.shopper = User.objects.create_customer_user('mona@example.com', 'Shiitake2026')
        self.headers = shopper_headers(self.shopper)

    def test_shopper_token_is_refused_outside_store_views(self):
        self.assertEqual(self.client.get('/api/organizations/', **self.headers).status_code, 403)
        self.assertEqual(self.client.get('/api/billing/subscriptions/', **self.headers).status_code, 403)
        response = self.client.post(
            '/api/v1/auth/password/change/', {'old_password': 'x', 'new_password': 'y'},
            content_type='application/json', **self.headers,
        )
        self.assertEqual(response.status_code, 403)

    def test_shopper_token_works_on_store_views(self):
        self.assertEqual(self.client.get(ACCOUNT + 'profile/', **self.headers).status_code, 200)
        self.assertEqual(self.client.get(ACCOUNT + 'wishlist/', **self.headers).status_code, 200)

    def test_full_token_works_on_store_views(self):
        owner = make_user(email='owner@example.com')
        headers = {'HTTP_AUTHORIZATION': f'Bearer {issue_tokens_for_user(owner)["access"]}'}
        self.assertEqual(self.client.get(ACCOUNT + 'profile/', **headers).status_code, 200)

    def test_anonymous_is_refused(self):
        self.assertEqual(self.client.get(ACCOUNT + 'profile/').status_code, 401)


class UnflaggedView(APIView):
    authentication_classes = [VersionedJWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({'ok': True})


class FlaggedView(UnflaggedView):
    allow_customer_scope = True


urlpatterns = [
    path('unflagged/', UnflaggedView.as_view()),
    path('flagged/', FlaggedView.as_view()),
]


@override_settings(ROOT_URLCONF=__name__)
class AllowCustomerScopeOptInTests(TestCase):
    def test_only_views_that_opt_in_accept_the_shopper_scope(self):
        headers = shopper_headers(User.objects.create_customer_user('mona@example.com', 'Shiitake2026'))
        self.assertEqual(self.client.get('/unflagged/', **headers).status_code, 403)
        self.assertEqual(self.client.get('/flagged/', **headers).status_code, 200)


class ProfileTests(AccountTestBase):
    def test_google_user_starts_incomplete_and_completes_with_put(self):
        user = User.objects.create_social_user(
            email='g@example.com', status=UserStatus.ACTIVE, email_verified_at=timezone.now(),
        )
        SocialAccount.objects.create(user=user, provider='google', provider_user_id='sub-1', email=user.email)
        headers = shopper_headers(user)

        profile = self.client.get(ACCOUNT + 'profile/', **headers).json()
        self.assertFalse(profile['complete'])
        self.assertIsNone(profile['signup_method'])

        response = self.put('profile/', {
            'first_name': 'جو', 'last_name': 'جل', 'mobile': '01012345678', 'country': 'EG',
            'city': str(giza().pk), 'address': 'المعادي',
        }, **headers)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()['complete'])
        self.assertEqual(response.json()['signup_method'], 'google')
        user.refresh_from_db()
        self.assertIsNone(user.phone)
        self.assertEqual(user.first_name, 'جو')

    def test_put_rejects_a_city_from_another_country(self):
        user = User.objects.create_customer_user('mona@example.com', 'Shiitake2026')
        response = self.put('profile/', {
            'first_name': 'م', 'last_name': 'ح', 'mobile': '+12025550123', 'country': 'US',
            'city': str(giza().pk), 'address': 'x',
        }, **shopper_headers(user))
        self.assertEqual(response.status_code, 400)


class OrderHistoryTests(AccountTestBase):
    def setUp(self):
        super().setUp()
        StoreSettings.objects.create(whatsapp_number='201026269640')
        self.honey = make_product('عسل سدر', regular='350.00')
        self.shopper = User.objects.create_customer_user('mona@example.com', 'Shiitake2026')
        self.headers = shopper_headers(self.shopper)

    def test_signed_in_order_appears_in_history_and_is_private(self):
        placed = self.client.post(
            '/api/product/store/orders/', order_body([(self.honey, 2)]), content_type='application/json',
            **self.headers,
        )
        self.assertEqual(placed.status_code, 201, placed.content)
        reference = placed.json()['reference']
        self.assertEqual(Order.objects.get().user, self.shopper)

        history = self.client.get(ACCOUNT + 'orders/', **self.headers).json()
        self.assertEqual(history['count'], 1)
        self.assertEqual(history['results'][0]['reference'], reference)
        self.assertEqual(history['results'][0]['status'], 'new')
        self.assertEqual(history['results'][0]['item_count'], 2)

        detail = self.client.get(ACCOUNT + f'orders/{reference}/', **self.headers)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()['items'][0]['quantity'], 2)

        other = shopper_headers(User.objects.create_customer_user('other@example.com', 'Shiitake2026'))
        self.assertEqual(self.client.get(ACCOUNT + f'orders/{reference}/', **other).status_code, 404)
        self.assertEqual(self.client.get(ACCOUNT + 'orders/', **other).json()['count'], 0)


class WishlistTests(AccountTestBase):
    def setUp(self):
        super().setUp()
        self.shopper = User.objects.create_customer_user('mona@example.com', 'Shiitake2026')
        self.headers = shopper_headers(self.shopper)
        self.honey = make_product('عسل سدر')
        self.tea = make_product('شاي أخضر')
        self.hidden = make_product('منتج مخفي', is_active=False)

    def test_merge_stores_the_union_drops_unknown_ids_and_is_idempotent(self):
        WishlistItem.objects.create(user=self.shopper, product=self.honey)
        body = {'product_ids': [str(self.tea.pk), str(self.honey.pk), str(self.hidden.pk), str(uuid.uuid4())]}
        first = self.post('wishlist/merge/', body, **self.headers)
        second = self.post('wishlist/merge/', body, **self.headers)
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(first.json(), second.json())
        self.assertEqual(set(first.json()['product_ids']), {str(self.honey.pk), str(self.tea.pk)})
        self.assertEqual(len(first.json()['products']), 2)
        self.assertEqual(WishlistItem.objects.filter(user=self.shopper).count(), 2)

    def test_put_and_delete_one_product(self):
        added = self.put(f'wishlist/{self.tea.pk}/', **self.headers)
        self.assertEqual(added.json()['product_ids'], [str(self.tea.pk)])
        self.assertEqual(self.put(f'wishlist/{self.hidden.pk}/', **self.headers).status_code, 404)
        removed = self.client.delete(ACCOUNT + f'wishlist/{self.tea.pk}/', **self.headers)
        self.assertEqual(removed.json()['product_ids'], [])

    def test_wishlists_are_per_user(self):
        self.put(f'wishlist/{self.tea.pk}/', **self.headers)
        other = shopper_headers(User.objects.create_customer_user('other@example.com', 'Shiitake2026'))
        self.assertEqual(self.client.get(ACCOUNT + 'wishlist/', **other).json()['product_ids'], [])
