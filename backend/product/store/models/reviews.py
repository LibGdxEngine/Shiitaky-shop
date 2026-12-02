from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinLengthValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count

from apps.common.models import BaseModel


class ProductReview(BaseModel):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    product = models.ForeignKey('store.Product', on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='store_reviews',
    )
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    name = models.CharField(max_length=60)
    title = models.CharField(max_length=120, blank=True)
    body = models.TextField(max_length=1000, validators=[MinLengthValidator(10)])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    # Set only for a signed-in user with a delivered order containing the product.
    is_verified_buyer = models.BooleanField(default=False)
    admin_reply = models.TextField(blank=True)
    ip_hash = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5), name='store_review_rating_range',
            ),
        ]

    def __str__(self):
        return f'{self.product} · {self.rating}★'


def recompute_rating(product_id):
    """
    Rewrites a product's rating aggregates from its approved reviews. Idempotent, so callers
    may run it as often as they like and the numbers cannot drift.
    """
    from .catalog import Product

    stats = ProductReview.objects.filter(
        product_id=product_id, status=ProductReview.Status.APPROVED,
    ).aggregate(average=Avg('rating'), count=Count('id'))
    average = Decimal(str(stats['average'] or 0)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    Product.objects.filter(pk=product_id).update(rating_average=average, review_count=stats['count'])
