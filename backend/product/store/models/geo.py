from django.db import models

from apps.common.models import BaseModel


class Country(BaseModel):
    iso2 = models.CharField(max_length=2, unique=True)
    name_ar = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    dial_code = models.CharField(max_length=6, help_text='With the leading +, e.g. +20.')
    mobile_pattern = models.CharField(
        max_length=200, blank=True, help_text='Regex for the local mobile format, used for client-side hints.',
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'name_en']
        verbose_name_plural = 'countries'

    def __str__(self):
        return f'{self.name_ar} ({self.iso2})'


class City(BaseModel):
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name='cities')
    name_ar = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    shipping_fee = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text='Delivery fee for this city. Leave empty to use the default fee in Store settings.',
    )

    class Meta:
        ordering = ['sort_order', 'name_ar']
        verbose_name_plural = 'cities'
        constraints = [
            models.UniqueConstraint(fields=['country', 'name_ar'], name='store_city_unique_per_country'),
        ]

    def __str__(self):
        return self.name_ar
