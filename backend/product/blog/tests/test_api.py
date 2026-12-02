from datetime import timedelta
from urllib.parse import quote

from django.test import TestCase
from django.utils import timezone

from product.blog.models import BlogCategory, Post, PostImage
from product.store.tests.factories import make_product
from product.store.tests.utils import NoEnqueueMixin

BASE = '/api/product/blog'


class BlogApiTests(NoEnqueueMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.recipes = BlogCategory.objects.create(name='وصفات')
        self.news = BlogCategory.objects.create(name='أخبار', order=1)
        self.post = Post.objects.create(
            title='فوائد عسل السدر', status=Post.Status.PUBLISHED, category=self.recipes,
            body='<p>نص</p><script>alert(1)</script>', is_featured=True,
            published_at=timezone.now() - timedelta(days=1),
        )
        self.draft = Post.objects.create(title='مسودة', status=Post.Status.DRAFT)
        self.future = Post.objects.create(
            title='لاحقاً', status=Post.Status.PUBLISHED, published_at=timezone.now() + timedelta(days=1),
        )

    def test_list_is_published_only_and_paginated_by_twelve(self):
        for index in range(13):
            Post.objects.create(
                title=f'مقال {index}', status=Post.Status.PUBLISHED, category=self.news,
                published_at=timezone.now() - timedelta(days=2, minutes=index),
            )
        data = self.client.get(f'{BASE}/posts/').json()
        self.assertEqual(data['count'], 14)
        self.assertEqual(len(data['results']), 12)
        self.assertEqual(data['results'][0]['slug'], self.post.slug)
        slugs = {row['slug'] for row in data['results']}
        self.assertNotIn(self.draft.slug, slugs)
        self.assertNotIn(self.future.slug, slugs)

    def test_filters_by_category_and_featured(self):
        Post.objects.create(title='خبر', status=Post.Status.PUBLISHED, category=self.news)
        by_category = self.client.get(f'{BASE}/posts/', {'category': self.recipes.slug}).json()
        self.assertEqual([row['slug'] for row in by_category['results']], [self.post.slug])
        featured = self.client.get(f'{BASE}/posts/', {'featured': 'true'}).json()
        self.assertEqual([row['slug'] for row in featured['results']], [self.post.slug])

    def test_detail_by_encoded_arabic_slug_with_gallery_and_active_related(self):
        active = make_product('عسل سدر')
        hidden = make_product('مخفي', is_active=False)
        self.post.related_products.set([active, hidden])
        image = PostImage(post=self.post, caption='جرة', renditions={
            'source': 'blog/images/a.webp', 'width': 640, 'height': 480,
            'renditions': {'320': 'blog/images/r/a-320.webp'},
        })
        image.image.name = 'blog/images/a.webp'
        PostImage.objects.bulk_create([image])

        response = self.client.get(f'{BASE}/posts/{quote(self.post.slug)}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertNotIn('<script>', data['body'])
        self.assertEqual(data['category']['slug'], self.recipes.slug)
        self.assertEqual([p['slug'] for p in data['related_products']], [active.slug])
        self.assertEqual(data['gallery'][0]['caption'], 'جرة')
        self.assertEqual(data['gallery'][0]['image']['renditions']['320'], '/media/blog/images/r/a-320.webp')
        self.assertNotIn('author', data)

    def test_draft_and_future_posts_are_404(self):
        for post in (self.draft, self.future):
            response = self.client.get(f'{BASE}/posts/{quote(post.slug)}/')
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()['error']['code'], 'not_found')

    def test_categories(self):
        data = self.client.get(f'{BASE}/categories/').json()
        self.assertEqual([row['slug'] for row in data], [self.recipes.slug, self.news.slug])

    def test_no_django_cache_headers(self):
        for url in (f'{BASE}/posts/', f'{BASE}/posts/{quote(self.post.slug)}/', f'{BASE}/categories/'):
            with self.subTest(url=url):
                self.assertNotIn('max-age', self.client.get(url).get('Cache-Control', ''))
