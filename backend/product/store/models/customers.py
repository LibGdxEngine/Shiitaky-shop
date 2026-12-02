from django.conf import settings
from django.db import models

from apps.common.models import BaseModel


class CustomerProfile(BaseModel):
    """
    Store-side customer data. The mobile is deliberately not User.phone: that column is unique
    and drives phone login and reset, so an unverified shopper number must never land there.
    """
    class SignupMethod(models.TextChoices):
        EMAIL = 'email', 'Email'
        GOOGLE = 'google', 'Google'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='customer_profile')
    mobile = models.CharField(max_length=20, blank=True, db_index=True, help_text='E.164, not verified, not unique.')
    country = models.ForeignKey('store.Country', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    city = models.ForeignKey('store.City', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    address = models.TextField(blank=True)
    signup_method = models.CharField(max_length=10, choices=SignupMethod.choices, default=SignupMethod.EMAIL)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return str(self.user)

    @property
    def is_complete(self):
        return bool(self.mobile and self.country_id and self.city_id and self.address)


class WishlistItem(BaseModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wishlist_items')
    product = models.ForeignKey('store.Product', on_delete=models.CASCADE, related_name='wishlisted_by')

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['user', 'product'], name='store_wishlist_unique_product'),
        ]

    def __str__(self):
        return f'{self.user} ♥ {self.product}'
