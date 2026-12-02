from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from product.store.models import Product, ProductReview
from product.store.tests.factories import make_product
from product.store.tests.utils import NoEnqueueMixin, plain_static_storage


def review(product, rating, status=ProductReview.Status.PENDING):
    return ProductReview.objects.create(
        product=product, rating=rating, name='Customer', body='A genuinely useful review body.', status=status,
    )


class ReviewAggregateTests(NoEnqueueMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.product = make_product()

    def assertAggregate(self, average, count):
        product = Product.objects.get(pk=self.product.pk)
        self.assertEqual(product.rating_average, Decimal(average))
        self.assertEqual(product.review_count, count)

    def test_only_approved_reviews_count_after_commit(self):
        with self.captureOnCommitCallbacks(execute=True):
            review(self.product, 5, ProductReview.Status.APPROVED)
            review(self.product, 4, ProductReview.Status.APPROVED)
            review(self.product, 1)  # pending
            review(self.product, 1, ProductReview.Status.REJECTED)
        self.assertAggregate('4.50', 2)

    def test_status_change_and_delete_keep_aggregate_correct(self):
        with self.captureOnCommitCallbacks(execute=True):
            first = review(self.product, 5, ProductReview.Status.APPROVED)
            second = review(self.product, 2, ProductReview.Status.APPROVED)
        self.assertAggregate('3.50', 2)

        with self.captureOnCommitCallbacks(execute=True):
            second.status = ProductReview.Status.REJECTED
            second.save()
        self.assertAggregate('5.00', 1)

        with self.captureOnCommitCallbacks(execute=True):
            first.delete()
        self.assertAggregate('0.00', 0)

    def test_rounding_of_average(self):
        with self.captureOnCommitCallbacks(execute=True):
            for rating in (5, 4, 4):
                review(self.product, rating, ProductReview.Status.APPROVED)
        self.assertAggregate('4.33', 3)


@plain_static_storage
class ReviewAdminAggregateTests(NoEnqueueMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_superuser(email='admin@example.com', phone='+201011112222', password='pw-Admin-123')
        self.client.force_login(self.admin)
        self.product = make_product()
        self.reviews = [review(self.product, rating) for rating in (5, 3, 4)]
        self.url = reverse('admin:store_productreview_changelist')

    def act(self, action, reviews):
        return self.client.post(self.url + '?status=all', {
            'action': action,
            '_selected_action': [str(r.pk) for r in reviews],
        })

    def aggregate(self):
        product = Product.objects.get(pk=self.product.pk)
        return product.rating_average, product.review_count

    def test_bulk_approve_reject_and_delete(self):
        self.act('mark_approved', self.reviews)
        self.assertEqual(self.aggregate(), (Decimal('4.00'), 3))

        self.act('mark_rejected', self.reviews[:1])
        self.assertEqual(self.aggregate(), (Decimal('3.50'), 2))

        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.url + '?status=all', {
                'action': 'delete_selected',
                '_selected_action': [str(self.reviews[1].pk)],
                'post': 'yes',
            })
        self.assertFalse(ProductReview.objects.filter(pk=self.reviews[1].pk).exists())
        self.assertEqual(self.aggregate(), (Decimal('4.00'), 1))

    def test_changelist_defaults_to_pending_and_counts_them(self):
        review(self.product, 5, ProductReview.Status.APPROVED)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['cl'].result_list), 3)
        self.assertContains(response, 'Reviews (3 pending)')
        all_reviews = self.client.get(self.url + '?status=all')
        self.assertEqual(len(all_reviews.context['cl'].result_list), 4)
