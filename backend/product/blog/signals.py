from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from product.blog.models import BlogCategory, Post, PostImage
from product.store import revalidation


def post_tags(slugs):
    return ['blog', *(f'post:{slug}' for slug in slugs if slug)]


def revalidate_posts(ids):
    ids = list(ids)
    if ids:
        revalidation.revalidate(post_tags(Post.objects.filter(pk__in=ids).values_list('slug', flat=True)))


@receiver([post_save, post_delete], sender=Post)
def post_changed(sender, instance, **kwargs):
    revalidation.revalidate(post_tags([instance.slug]))


@receiver([post_save, post_delete], sender=PostImage)
def post_image_changed(sender, instance, **kwargs):
    revalidate_posts([instance.post_id])


@receiver([post_save, post_delete], sender=BlogCategory)
def blog_category_changed(sender, instance, **kwargs):
    revalidation.revalidate(['blog'])
