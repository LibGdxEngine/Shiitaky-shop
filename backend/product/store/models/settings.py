from decimal import Decimal

from django.db import models

from apps.common.models import TimeStampedModel

SOLO_PK = 1


class StoreSettings(TimeStampedModel):
    """
    Singleton holding the admin-editable shop settings; always read through get_solo().
    """
    id = models.PositiveSmallIntegerField(primary_key=True, default=SOLO_PK, editable=False)
    whatsapp_number = models.CharField(
        max_length=20, default='201026269640', help_text='International digits only, no + (used in wa.me links).',
    )
    shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0'))
    shipping_note = models.CharField(max_length=255, blank=True)
    order_max_items = models.PositiveIntegerField(default=20)

    class Meta:
        verbose_name = 'store settings'
        verbose_name_plural = 'store settings'

    def __str__(self):
        return 'Store settings'

    def save(self, *args, **kwargs):
        self.pk = SOLO_PK
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=SOLO_PK)
        return obj
