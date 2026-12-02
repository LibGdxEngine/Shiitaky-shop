from unittest import mock

import httpx
from django.test import TestCase, override_settings
from kombu.exceptions import OperationalError

from product.store import revalidation
from product.store.tasks import revalidate_frontend
from product.store.tests.factories import make_product


class RevalidateEnqueueTests(TestCase):
    @mock.patch('product.store.tasks.revalidate_frontend.delay')
    def test_enqueues_once_after_commit_with_sorted_unique_tags(self, delay):
        with self.captureOnCommitCallbacks(execute=True):
            revalidation.revalidate(['product:b', 'catalog', 'catalog', '', 'product:a'])
        delay.assert_called_once_with(['catalog', 'product:a', 'product:b'])

    @mock.patch('product.store.tasks.revalidate_frontend.delay')
    def test_nothing_is_enqueued_without_commit(self, delay):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            revalidation.revalidate(['catalog'])
        self.assertEqual(len(callbacks), 1)
        delay.assert_not_called()

    @mock.patch('product.store.tasks.revalidate_frontend.delay', side_effect=OperationalError('broker down'))
    def test_broker_down_is_logged_not_raised(self, delay):
        with self.assertLogs('product.store.revalidation', 'WARNING') as logs, \
                self.captureOnCommitCallbacks(execute=True):
            make_product(name='x')
        self.assertTrue(any('revalidate.enqueue_failed' in line for line in logs.output))

    @mock.patch('product.store.tasks.revalidate_frontend.delay')
    def test_suppression_silences_saves(self, delay):
        with self.captureOnCommitCallbacks(execute=True), revalidation.suppress_revalidation():
            make_product(name='bulk')
        delay.assert_not_called()

    @mock.patch('product.store.tasks.revalidate_frontend.delay')
    def test_product_save_revalidates_catalog_and_product(self, delay):
        with self.captureOnCommitCallbacks(execute=True):
            product = make_product(name='عسل')
        delay.assert_called_once_with(['catalog', f'product:{product.slug}'])


class RevalidateTaskTests(TestCase):
    @override_settings(REVALIDATE_SECRET='')
    @mock.patch('product.store.tasks.httpx.post')
    def test_skipped_without_secret(self, post):
        self.assertEqual(revalidate_frontend.apply(args=[['catalog']]).get(), 0)
        post.assert_not_called()

    @override_settings(REVALIDATE_SECRET='s3cret', NEXT_REVALIDATE_URL='http://frontend:3000/api/revalidate')
    @mock.patch('product.store.tasks.httpx.post')
    def test_posts_tags_with_secret_header(self, post):
        post.return_value = httpx.Response(200, request=httpx.Request('POST', 'http://frontend:3000/api/revalidate'))
        self.assertEqual(revalidate_frontend.apply(args=[['catalog', 'geo']]).get(), 2)
        _, kwargs = post.call_args
        self.assertEqual(kwargs['json'], {'tags': ['catalog', 'geo']})
        self.assertEqual(kwargs['headers'], {'x-revalidate-secret': 's3cret'})

    @override_settings(REVALIDATE_SECRET='s3cret')
    @mock.patch('product.store.tasks.httpx.post', side_effect=httpx.ConnectError('down'))
    def test_eager_unreachable_frontend_is_one_attempt_without_retry(self, post):
        with self.assertLogs('product.store.tasks', 'WARNING'):
            result = revalidate_frontend.apply(args=[['catalog']])
        self.assertEqual(result.get(), 0)
        self.assertEqual(post.call_count, 1)
        self.assertEqual(post.call_args.kwargs['timeout'].connect, 1.0)
