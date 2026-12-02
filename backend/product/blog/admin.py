from django.conf import settings
from django.contrib import admin, messages
from django.utils import timezone

from product.blog.models import BlogCategory, Post, PostImage
from product.blog.signals import revalidate_posts
from product.store.admin import STORE_ADMIN_MEDIA, thumbnail


@admin.register(BlogCategory)
class BlogCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'order')
    list_editable = ('order',)
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}

    class Media:
        css = STORE_ADMIN_MEDIA


class PostImageInline(admin.TabularInline):
    model = PostImage
    extra = 0
    fields = ('preview', 'image', 'caption', 'position')
    readonly_fields = ('preview',)

    @admin.display(description='Preview')
    def preview(self, obj):
        return thumbnail(obj.image, obj.renditions, size=64)


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('thumb', 'title', 'category', 'status', 'published_at', 'is_featured')
    list_display_links = ('thumb', 'title')
    list_filter = ('status', 'is_featured', 'category')
    search_fields = ('title', 'excerpt')
    prepopulated_fields = {'slug': ('title',)}
    autocomplete_fields = ('related_products',)
    date_hierarchy = 'published_at'
    readonly_fields = ('reading_minutes',)
    inlines = (PostImageInline,)
    actions = ('publish', 'unpublish')

    class Media:
        css = STORE_ADMIN_MEDIA

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('category')

    def view_on_site(self, obj):
        return f'{settings.STOREFRONT_URL.rstrip("/")}/blog/{obj.slug}'

    def save_model(self, request, obj, form, change):
        if not obj.author_id:
            obj.author = request.user
        super().save_model(request, obj, form, change)

    @admin.display(description='Cover')
    def thumb(self, obj):
        return thumbnail(obj.cover_image, obj.cover_renditions)

    @admin.action(description='Publish selected posts')
    def publish(self, request, queryset):
        ids = list(queryset.values_list('pk', flat=True))
        queryset.filter(published_at=None).update(published_at=timezone.now())
        updated = queryset.update(status=Post.Status.PUBLISHED)
        revalidate_posts(ids)
        self.message_user(request, f'{updated} post(s) published.', messages.SUCCESS)

    @admin.action(description='Unpublish selected posts')
    def unpublish(self, request, queryset):
        ids = list(queryset.values_list('pk', flat=True))
        updated = queryset.update(status=Post.Status.DRAFT)
        revalidate_posts(ids)
        self.message_user(request, f'{updated} post(s) unpublished.', messages.SUCCESS)
