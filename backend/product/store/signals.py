from django.db import transaction
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from product.store import revalidation
from product.store.models import (
    Category,
    City,
    Country,
    CustomerProfile,
    Product,
    ProductImage,
    ProductReview,
    StoreSettings,
    recompute_rating,
)

STORE_STAFF_GROUP = 'Store staff'

# Staff run the catalog, blog, orders, reviews and customers, but never delete orders or customers.
STORE_STAFF_PERMISSIONS = {
    'store': {
        'category': ('view', 'change', 'add'),
        'product': ('view', 'change', 'add'),
        'productimage': ('view', 'change', 'add', 'delete'),
        'order': ('view', 'change'),
        'orderitem': ('view',),
        'productreview': ('view', 'change', 'delete'),
        'customerprofile': ('view', 'change'),
        'country': ('view', 'change'),
        'city': ('view', 'change'),
        'storesettings': ('view', 'change'),
    },
    'blog': {
        'blogcategory': ('view', 'change', 'add'),
        'post': ('view', 'change', 'add'),
        'postimage': ('view', 'change', 'add', 'delete'),
    },
}


def ensure_store_staff_group(sender=None, apps=None, using='default', **kwargs):
    """
    post_migrate handler: creates the "Store staff" group and adds its permissions.

    Permissions are created first for both apps because post_migrate fires per app and blog's
    may not exist yet. Grants are only ever added, so permissions given by hand in the admin
    survive later migrations.
    """
    from django.apps import apps as global_apps
    from django.contrib.auth.management import create_permissions
    from django.contrib.auth.models import Group, Permission

    for label in STORE_STAFF_PERMISSIONS:
        create_permissions(global_apps.get_app_config(label), verbosity=0, using=using)

    group, _ = Group.objects.using(using).get_or_create(name=STORE_STAFF_GROUP)
    codenames = [
        (label, f'{action}_{model}')
        for label, models in STORE_STAFF_PERMISSIONS.items()
        for model, actions in models.items()
        for action in actions
    ]
    permissions = [
        permission
        for label, codename in codenames
        for permission in Permission.objects.using(using).filter(content_type__app_label=label, codename=codename)
    ]
    group.permissions.add(*permissions)


def _on_commit(callback):
    transaction.on_commit(callback, robust=True)


@receiver([post_save, post_delete], sender=Product)
def product_changed(sender, instance, **kwargs):
    revalidation.revalidate(revalidation.product_tags([instance.slug]))


@receiver(m2m_changed, sender=Product.categories.through)
def product_categories_changed(sender, instance, action, reverse, **kwargs):
    if action not in ('post_add', 'post_remove', 'post_clear') or reverse:
        return
    Product.objects.filter(pk=instance.pk).update(search_extra=instance.build_search_extra())
    revalidation.revalidate(revalidation.product_tags([instance.slug]))


@receiver([post_save, post_delete], sender=ProductImage)
def product_image_changed(sender, instance, **kwargs):
    revalidation.revalidate_products([instance.product_id])


@receiver([post_save, post_delete], sender=Category)
def category_changed(sender, instance, **kwargs):
    revalidation.revalidate(['catalog', f'category:{instance.slug}'])


@receiver([post_save, post_delete], sender=ProductReview)
def review_changed(sender, instance, **kwargs):
    product_id = instance.product_id
    _on_commit(lambda: recompute_rating(product_id))
    if instance.status == ProductReview.Status.APPROVED:
        revalidation.revalidate_products([product_id])


@receiver([post_save, post_delete], sender=StoreSettings)
def settings_changed(sender, instance, **kwargs):
    revalidation.revalidate(['catalog'])


@receiver([post_save, post_delete], sender=Country)
@receiver([post_save, post_delete], sender=City)
def geo_changed(sender, instance, **kwargs):
    revalidation.revalidate(['geo'])


def clear_reclaimed_contact_data(sender, user, **kwargs):
    """
    A reclaimed account's store contact data was typed by whoever registered the email, not by
    its owner. Runs inside the reclaim transaction; an error here rolls the reclaim back.
    """
    CustomerProfile.objects.filter(user=user).update(mobile='', country=None, city=None, address='')
