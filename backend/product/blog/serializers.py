from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from product.blog.models import BlogCategory, Post
from product.store.serializers import ImageSerializer, ProductCardSerializer, image_payload


class BlogCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = BlogCategory
        fields = ['id', 'name', 'slug', 'order']


class PostCardSerializer(serializers.ModelSerializer):
    category = BlogCategorySerializer(read_only=True, allow_null=True)
    cover = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            'id', 'slug', 'title', 'excerpt', 'cover', 'category', 'published_at', 'reading_minutes', 'is_featured',
        ]

    @extend_schema_field(ImageSerializer(allow_null=True))
    def get_cover(self, obj):
        return image_payload(obj.cover_renditions, obj.title)


class PostGalleryImageSerializer(serializers.Serializer):
    image = ImageSerializer()
    caption = serializers.CharField(allow_blank=True)


class PostDetailSerializer(PostCardSerializer):
    gallery = serializers.SerializerMethodField()
    related_products = serializers.SerializerMethodField()

    class Meta(PostCardSerializer.Meta):
        fields = [
            *PostCardSerializer.Meta.fields, 'body', 'gallery', 'related_products', 'seo_title', 'seo_description',
            'updated_at',
        ]

    @extend_schema_field(PostGalleryImageSerializer(many=True))
    def get_gallery(self, obj):
        return [
            {'image': payload, 'caption': image.caption}
            for image in obj.images.all()
            if (payload := image_payload(image.renditions, image.caption or obj.title))
        ]

    @extend_schema_field(ProductCardSerializer(many=True))
    def get_related_products(self, obj):
        return ProductCardSerializer(obj.related_products.all(), many=True).data
