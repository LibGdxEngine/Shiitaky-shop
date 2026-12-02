from django.apps import AppConfig


class BlogConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'product.blog'
    label = 'blog'
    verbose_name = 'Blog'

    def ready(self):
        from product.blog import signals  # noqa: F401
