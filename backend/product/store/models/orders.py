import secrets
from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.common.models import BaseModel

# Base32 without the look-alikes 0/O/1/I, so a reference read out over the phone is unambiguous.
REFERENCE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
REFERENCE_PREFIX = 'SK-'
REFERENCE_LENGTH = 6


def generate_reference():
    return REFERENCE_PREFIX + ''.join(secrets.choice(REFERENCE_ALPHABET) for _ in range(REFERENCE_LENGTH))


class Order(BaseModel):
    class Status(models.TextChoices):
        NEW = 'new', 'New'
        CONFIRMED = 'confirmed', 'Confirmed'
        SHIPPED = 'shipped', 'Shipped'
        DELIVERED = 'delivered', 'Delivered'
        CANCELLED = 'cancelled', 'Cancelled'

    class Source(models.TextChoices):
        WHATSAPP = 'whatsapp', 'WhatsApp'

    # Tracking
    reference = models.CharField(max_length=12, unique=True, editable=False)
    idempotency_key = models.UUIDField(unique=True, help_text='Sent by the client so a retried checkout is saved once.')
    request_hash = models.CharField(
        max_length=64, blank=True, help_text='sha256 of the normalised body plus the user id when signed in.',
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW, db_index=True)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.WHATSAPP)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='store_orders',
    )

    # Customer
    customer_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, help_text='E.164')
    email = models.EmailField(blank=True)
    country = models.ForeignKey('store.Country', on_delete=models.PROTECT, related_name='orders')
    country_name = models.CharField(max_length=100)
    city = models.ForeignKey('store.City', on_delete=models.PROTECT, related_name='orders')
    city_name = models.CharField(max_length=100)
    address = models.TextField()
    notes = models.TextField(max_length=500, blank=True)

    # Money (EGP)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0'))
    shipping_waived = models.BooleanField(default=False, help_text='The free-shipping threshold removed the fee.')
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))

    # Records
    whatsapp_message = models.TextField(blank=True, help_text='The exact text handed to WhatsApp.')
    ip_hash = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['phone'], name='store_order_phone_idx'),
            models.Index(fields=['user', 'created_at'], name='store_order_user_created_idx'),
        ]

    def __str__(self):
        return self.reference

    def save(self, *args, **kwargs):
        if not self.reference:
            reference = generate_reference()
            while Order.objects.filter(reference=reference).exists():
                reference = generate_reference()
            self.reference = reference
        super().save(*args, **kwargs)


class OrderItem(BaseModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('store.Product', null=True, blank=True, on_delete=models.SET_NULL, related_name='order_items')
    name_snapshot = models.CharField(max_length=255)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    regular_price_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.quantity} × {self.name_snapshot}'
