from unittest import mock

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from product.blog.models import BlogCategory, Post
from product.store.tests.utils import NoEnqueueMixin, plain_static_storage


@plain_static_storage
class PostAdminTests(NoEnqueueMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.superuser = User.objects.create_superuser(
            email='admin@example.com', phone='+201011112222', password='pw-Admin-123',
        )
        self.client.force_login(self.superuser)
        self.category = BlogCategory.objects.create(name='وصفات')
        self.posts = [Post.objects.create(title=f'مقال {i}', category=self.category) for i in range(2)]
        self.url = reverse('admin:blog_post_changelist')

    def test_pages_render(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:blog_post_add')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:blog_post_change', args=[self.posts[0].pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:blog_blogcategory_changelist')).status_code, 200)

    def test_publish_and_unpublish_revalidate_once(self):
        with mock.patch('product.store.revalidation.revalidate') as revalidate:
            response = self.client.post(self.url, {
                'action': 'publish', '_selected_action': [str(p.pk) for p in self.posts],
            })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(revalidate.call_count, 1)
        self.assertEqual(sorted(revalidate.call_args.args[0]), sorted(['blog', *(f'post:{p.slug}' for p in self.posts)]))
        self.assertEqual(Post.objects.published().count(), 2)

        with mock.patch('product.store.revalidation.revalidate') as revalidate:
            self.client.post(self.url, {'action': 'unpublish', '_selected_action': [str(self.posts[0].pk)]})
        self.assertEqual(revalidate.call_count, 1)
        self.assertEqual(Post.objects.published().count(), 1)

    def test_add_post_sets_author(self):
        response = self.client.post(reverse('admin:blog_post_add'), {
            'title': 'جديد', 'slug': '', 'excerpt': '', 'body': '<p>نص</p>', 'category': str(self.category.pk),
            'status': 'draft', 'seo_title': '', 'seo_description': '',
            'images-TOTAL_FORMS': '0', 'images-INITIAL_FORMS': '0',
            'images-MIN_NUM_FORMS': '0', 'images-MAX_NUM_FORMS': '1000',
        })
        self.assertEqual(response.status_code, 302, getattr(response, 'context', None) and response.context['adminform'].form.errors)
        post = Post.objects.get(title='جديد')
        self.assertEqual(post.author, self.superuser)
        self.assertEqual(post.slug, 'جديد')
