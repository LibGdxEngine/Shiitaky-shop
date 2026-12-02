import math

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.html import strip_tags

from apps.common.models import BaseModel
from product.store.images import refresh_renditions
from product.store.models.catalog import rich_text_field
from product.store.text import sanitize, unique_slug

WORDS_PER_MINUTE = 200


class BlogCategory(BaseModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, allow_unicode=True, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']
        verbose_name_plural = 'blog categories'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*args, **kwargs)


class PostQuerySet(models.QuerySet):
    def published(self):
        return self.filter(status=Post.Status.PUBLISHED, published_at__lte=timezone.now())


class Post(BaseModel):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, allow_unicode=True, blank=True)
    excerpt = models.TextField(max_length=300, blank=True)
    cover_image = models.ImageField(upload_to='blog/covers/', blank=True)
    cover_renditions = models.JSONField(default=dict, blank=True, editable=False)
    body = rich_text_field()
    category = models.ForeignKey(BlogCategory, null=True, blank=True, on_delete=models.SET_NULL, related_name='posts')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='blog_posts',
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    is_featured = models.BooleanField(default=False)
    related_products = models.ManyToManyField('store.Product', blank=True, related_name='blog_posts')
    seo_title = models.CharField(max_length=200, blank=True)
    seo_description = models.CharField(max_length=320, blank=True)
    reading_minutes = models.PositiveSmallIntegerField(default=1, editable=False)

    objects = PostQuerySet.as_manager()

    class Meta:
        ordering = ['-published_at', '-created_at']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        if self.status == self.Status.PUBLISHED and not self.published_at:
            self.published_at = timezone.now()
        self.body = sanitize(self.body)
        words = len(strip_tags(self.body).split())
        self.reading_minutes = max(1, math.ceil(words / WORDS_PER_MINUTE))
        super().save(*args, **kwargs)
        refresh_renditions(self, 'cover_image', 'cover_renditions')


class PostImage(BaseModel):
    """
    Gallery images shown after the body; the v1 editor cannot place images inside the text.
    """
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='blog/images/')
    renditions = models.JSONField(default=dict, blank=True, editable=False)
    caption = models.CharField(max_length=255, blank=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['position', 'created_at']

    def __str__(self):
        return self.caption or self.image.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        refresh_renditions(self, 'image', 'renditions')
