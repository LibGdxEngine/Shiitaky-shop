from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from product.blog.models import BlogCategory, Post
from product.blog.serializers import BlogCategorySerializer, PostCardSerializer, PostDetailSerializer
from product.store.models import Product
from product.store.views import SLUG_PARAMETER, PublicReadMixin, as_bool


class PostPagination(PageNumberPagination):
    page_size = 12


@extend_schema(parameters=[
    OpenApiParameter('category', OpenApiTypes.STR, description='Blog category slug.'),
    OpenApiParameter('featured', OpenApiTypes.BOOL),
])
class PostListView(PublicReadMixin, ListAPIView):
    serializer_class = PostCardSerializer
    pagination_class = PostPagination

    def get_queryset(self):
        params = self.request.query_params
        queryset = Post.objects.published().select_related('category').order_by('-published_at', '-created_at')
        if params.get('category'):
            queryset = queryset.filter(category__slug=params['category'])
        if 'featured' in params:
            queryset = queryset.filter(is_featured=as_bool(params['featured']))
        return queryset


class PostDetailView(PublicReadMixin, APIView):
    @extend_schema(parameters=[SLUG_PARAMETER], responses=PostDetailSerializer)
    def get(self, request, slug):
        post = get_object_or_404(
            Post.objects.published().select_related('category').prefetch_related(
                'images',
                Prefetch(
                    'related_products',
                    queryset=Product.objects.filter(is_active=True).select_related('primary_category')
                    .prefetch_related('images').order_by('name'),
                ),
            ),
            slug=slug,
        )
        return Response(PostDetailSerializer(post).data)


class BlogCategoryListView(PublicReadMixin, APIView):
    @extend_schema(responses=BlogCategorySerializer(many=True))
    def get(self, request):
        return Response(BlogCategorySerializer(BlogCategory.objects.all(), many=True).data)
