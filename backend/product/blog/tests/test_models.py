from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from product.blog.models import Post
from product.store.tests.utils import NoEnqueueMixin, TempMediaMixin, png_upload


class PostModelTests(TempMediaMixin, NoEnqueueMixin, TestCase):
    def test_arabic_title_gets_arabic_slug(self):
        post = Post.objects.create(title='فوائد فطر الشيتاكي')
        self.assertEqual(post.slug, 'فوائد-فطر-الشيتاكي')

    def test_published_manager_hides_drafts_and_future_posts(self):
        live = Post.objects.create(title='live', status=Post.Status.PUBLISHED)
        Post.objects.create(title='draft')
        Post.objects.create(title='future', status=Post.Status.PUBLISHED, published_at=timezone.now() + timedelta(days=1))
        self.assertEqual(list(Post.objects.published()), [live])
        self.assertIsNotNone(live.published_at)

    def test_body_is_sanitised_and_reading_time_computed(self):
        body = '<p>' + 'كلمة ' * 450 + '</p><script>x()</script><a href="https://shiitakee.com/">هنا</a>'
        post = Post.objects.create(title='long', body=body)
        self.assertNotIn('<script>', post.body)
        self.assertNotIn('shiitakee.com', post.body)
        self.assertEqual(post.reading_minutes, 3)

    def test_cover_image_gets_renditions(self):
        post = Post.objects.create(title='cover', cover_image=png_upload(1200, 800, 'cover.png'))
        post.refresh_from_db()
        self.assertEqual(sorted(post.cover_renditions['renditions'], key=int), ['320', '640', '1024'])
