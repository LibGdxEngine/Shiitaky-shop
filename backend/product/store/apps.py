from django.apps import AppConfig
from django.db.models.signals import post_migrate


class StoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'product.store'
    label = 'store'
    verbose_name = 'Store'

    def ready(self):
        from apps.accounts.signals import account_reclaimed
        from product.store import signals

        post_migrate.connect(signals.ensure_store_staff_group, sender=self, dispatch_uid='store_staff_group')
        account_reclaimed.connect(signals.clear_reclaimed_contact_data, dispatch_uid='store_clear_reclaimed_contact')
