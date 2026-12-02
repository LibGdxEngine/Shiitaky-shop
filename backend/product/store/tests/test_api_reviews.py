from datetime import timedelta
from urllib.parse import quote

from django.test import TestCase
from rest_framework_simplejwt.tokens import AccessToken

from product.store.models import Order, Product, ProductReview
from product.store.tests.factories import (
    ClearCacheMixin,
    bearer,
    make_delivered_order,
    make_product,
    make_user,
)
from product.store.tests.utils import NoEnqueueMixin

BODY = 'منتج ممتاز وطعمه حلو جداً'


class ReviewApiTests(NoEnqueueMixin, ClearCacheMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.product = make_product('عسل سدر')
        self.url = f'/api/product/store/products/{quote(self.product.slug)}/reviews/'

    def submit(self, **overrides):
        extra = overrides.pop('headers', {})
        body = {'rating': 5, 'name': 'منى', 'body': BODY, **overrides}
        return self.client.post(self.url, body, content_type='application/json', **extra)

    def listed(self):
        return self.client.get(self.url).json()['results']

    def test_guest_review_is_pending_and_hidden(self):
        response = self.submit()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {'status': 'pending', 'message': 'تقييمك هيظهر بعد المراجعة'})
        review = ProductReview.objects.get()
        self.assertEqual(review.status, ProductReview.Status.PENDING)
        self.assertFalse(review.is_verified_buyer)
        self.assertEqual(len(review.ip_hash), 64)
        self.assertEqual(self.listed(), [])

    def test_approval_lists_review_and_updates_aggregates(self):
        self.submit(rating=4)
        self.submit(rating=2, name='سارة')
        with self.captureOnCommitCallbacks(execute=True):
            for review in ProductReview.objects.all():
                review.status = ProductReview.Status.APPROVED
                review.save()
        listed = self.listed()
        self.assertEqual(len(listed), 2)
        self.assertNotIn('user', listed[0])
        self.assertNotIn('ip_hash', listed[0])
        detail = self.client.get(f'/api/product/store/products/{quote(self.product.slug)}/').json()
        self.assertEqual(detail['rating_average'], '3.00')
        self.assertEqual(detail['review_count'], 2)
        self.assertEqual(detail['rating']['distribution'], {'5': 0, '4': 1, '3': 0, '2': 1, '1': 0})
        by_rating = self.client.get(self.url, {'ordering': '-rating'}).json()['results']
        self.assertEqual([r['rating'] for r in by_rating], [4, 2])

    def test_verified_only_for_signed_in_buyer_with_delivered_order(self):
        buyer = make_user(email='buyer@example.com', first_name='Omar', last_name='Hassan')
        make_delivered_order(buyer, self.product)
        self.assertEqual(self.submit(name='', headers=bearer(buyer)).status_code, 201)
        review = ProductReview.objects.get(user=buyer)
        self.assertTrue(review.is_verified_buyer)
        self.assertEqual(review.name, 'Omar H.')

        pending_buyer = make_user(email='new@example.com', phone='+12025550124')
        make_delivered_order(pending_buyer, self.product, status=Order.Status.SHIPPED)
        self.submit(headers=bearer(pending_buyer))
        self.assertFalse(ProductReview.objects.get(user=pending_buyer).is_verified_buyer)

        other = make_product('منتج آخر')
        other_buyer = make_user(email='other@example.com', phone='+12025550125')
        make_delivered_order(other_buyer, other)
        self.submit(headers=bearer(other_buyer))
        self.assertFalse(ProductReview.objects.get(user=other_buyer).is_verified_buyer)

    def test_expired_token_posts_as_guest(self):
        user = make_user()
        token = AccessToken.for_user(user)
        token.set_exp(lifetime=-timedelta(minutes=5))
        response = self.submit(headers={'HTTP_AUTHORIZATION': f'Bearer {token}'})
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(ProductReview.objects.get().user)

    def test_invalid_rating_body_and_missing_guest_name(self):
        cases = [
            ({'rating': 6}, 'rating'),
            ({'rating': 0}, 'rating'),
            ({'body': 'قصير'}, 'body'),
            ({'body': 'x' * 1001}, 'body'),
            ({'name': ''}, 'name'),
        ]
        for overrides, field in cases:
            with self.subTest(field=field, overrides=overrides):
                response = self.submit(**overrides)
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json()['error']['fields'])
        self.assertFalse(ProductReview.objects.exists())

    def test_honeypot_is_rejected(self):
        response = self.submit(website='spam')
        self.assertEqual(response.status_code, 400)
        self.assertIn('website', response.json()['error']['fields'])
        self.assertFalse(ProductReview.objects.exists())

    def test_sixth_review_in_an_hour_is_throttled(self):
        for _ in range(5):
            self.assertEqual(self.submit().status_code, 201)
        self.assertEqual(self.submit().status_code, 429)
        # Reading reviews is never throttled by the review bucket.
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_inactive_product_cannot_be_reviewed(self):
        Product.objects.filter(pk=self.product.pk).update(is_active=False)
        self.assertEqual(self.submit().status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 404)
