"""
Public storefront API.

Catalog reads are fetched by Next.js with cache tags, so they carry no Django cache and no
Cache-Control max-age: tag revalidation must always reach fresh rows. Only the browser-called
search keeps a 60s cache. Reads use ``authentication_classes = []`` so nothing varies on cookies.
"""

import hashlib
import json
import logging
import uuid
from functools import lru_cache
from pathlib import Path

from django.core.cache import cache
from django.db import IntegrityError
from django.db.models import Case, Count, F, IntegerField, Prefetch, Q, Value, When, Window
from django.db.models.functions import RowNumber
from django.shortcuts import get_object_or_404
from django.utils.cache import patch_response_headers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.mixins import ListModelMixin
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import StandardResultsSetPagination
from core.api_errors import error_response
from product.blog.models import Post
from product.store import checkout
from product.store.authentication import OptionalJWTAuthentication
from product.store.models import (
    Category,
    City,
    Country,
    Order,
    OrderItem,
    Product,
    ProductReview,
    StoreSettings,
)
from product.store.search import normalize_ar
from product.store.serializers import (
    CategorySerializer,
    CountrySerializer,
    HomeSerializer,
    OrderCreatedSerializer,
    OrderCreateSerializer,
    ProductCardSerializer,
    ProductDetailSerializer,
    PublicSettingsSerializer,
    QuoteRequestSerializer,
    QuoteResponseSerializer,
    ReviewCreatedSerializer,
    ReviewCreateSerializer,
    ReviewSerializer,
    SearchResponseSerializer,
    SearchResultSerializer,
    SlugsSerializer,
    image_payload,
)
from product.store.throttles import (
    StoreOrdersIPThrottle,
    StoreOrdersPhoneThrottle,
    StoreQuoteThrottle,
    StoreReviewsThrottle,
    StoreSearchThrottle,
    client_ip,
    hash_ip,
)

logger = logging.getLogger(__name__)

REFERENCE_ATTEMPTS = 3
HOME_HERO_LIMIT = 5
HOME_TAB_LIMIT = 8
HOME_HONEY_LIMIT = 4
HOME_POSTS_LIMIT = 3
# The honey offer shows the first home category whose name contains this word.
HONEY_KEYWORD = normalize_ar('عسل')
RELATED_LIMIT = 8
SEARCH_MIN_LENGTH = 2
SEARCH_DEFAULT_LIMIT = 8
SEARCH_MAX_LIMIT = 20
SEARCH_CACHE_SECONDS = 60
REVIEW_PENDING_MESSAGE = 'تقييمك هيظهر بعد المراجعة'
HOME_CATEGORY_TABS = 6
HOME_SEED_PATH = Path(__file__).resolve().parent / 'fixtures' / 'home_seed.json'
LIST_IDS_MAX = 100

SLUG_PARAMETER = OpenApiParameter('slug', OpenApiTypes.STR, OpenApiParameter.PATH)
PRODUCT_ORDERINGS = {
    'newest': ('-created_at',),
    'price': ('price', 'name'),
    '-price': ('-price', 'name'),
    'name': ('name',),
    '-rating': ('-rating_average', '-review_count', 'name'),
}
DEFAULT_PRODUCT_ORDERING = ('-is_bestseller', 'name')
REVIEW_ORDERINGS = {'-created_at': ('-created_at',), '-rating': ('-rating', '-created_at')}


def active_products():
    return Product.objects.filter(is_active=True)


def card_queryset():
    return active_products().select_related('primary_category').prefetch_related('images')


def fetch_in_order(ids):
    """
    Loads cards for ``ids`` in one query (plus the image prefetch) and keeps the given order.
    """
    products = card_queryset().in_bulk(ids)
    return [products[pk] for pk in ids if pk in products]


def as_bool(value):
    return str(value).lower() in ('1', 'true', 'yes')


class PublicReadMixin:
    authentication_classes = []
    permission_classes = [AllowAny]
    # Lets an ISR fetch from the storefront server skip throttling (see store.throttles).
    storefront_catalog_read = True


class ProductPagination(StandardResultsSetPagination):
    page_size = 24


class ReviewPagination(PageNumberPagination):
    page_size = 10


# --- Home, settings, geo ------------------------------------------------------------------

@lru_cache(maxsize=1)
def seeded_category_tabs():
    """
    The landing's category tabs from the import seed: ``[(category source_id, short label), ...]``
    in the seeded order. Empty when the seed is missing, which falls back to ``home_order``.
    """
    try:
        seed = json.loads(HOME_SEED_PATH.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ()
    return tuple(
        (tab['category_id'], tab.get('label') or '')
        for tab in seed.get('tabs') or [] if isinstance(tab, dict) and tab.get('category_id')
    )


def home_category_tabs(categories):
    """
    Picks the categories shown as shop tabs: the seeded ones in seed order (with their short
    labels), else the first home categories by ``home_order``. Always at most HOME_CATEGORY_TABS.
    """
    by_source = {category.source_id: category for category in categories if category.source_id}
    picked = [(by_source[source_id], label) for source_id, label in seeded_category_tabs() if source_id in by_source]
    if not picked:
        picked = [(category, '') for category in categories]
    return [(category, label or category.name) for category, label in picked[:HOME_CATEGORY_TABS]]


class HomeView(PublicReadMixin, APIView):
    @extend_schema(responses=HomeSerializer)
    def get(self, request):
        store = StoreSettings.get_solo()
        categories = list(
            Category.objects.filter(is_active=True, show_on_home=True)
            .annotate(product_count=Count('products', filter=Q(products__is_active=True)))
            .order_by('home_order', 'name')
        )
        flagged = list(
            active_products().filter(Q(is_featured=True) | Q(is_bestseller=True) | Q(on_sale=True))
            .values('id', 'is_featured', 'featured_order', 'is_bestseller', 'on_sale', 'in_stock', 'name')
        )
        hero_ids = [row['id'] for row in sorted(
            (row for row in flagged if row['is_featured']), key=lambda row: (row['featured_order'], row['name']),
        )][:HOME_HERO_LIMIT]
        best_ids = [row['id'] for row in sorted(
            (row for row in flagged if row['is_bestseller']), key=lambda row: (not row['in_stock'], row['name']),
        )][:HOME_TAB_LIMIT]
        offer_ids = [row['id'] for row in sorted(
            (row for row in flagged if row['on_sale']),
            key=lambda row: (not row['in_stock'], not row['is_bestseller'], row['name']),
        )][:HOME_TAB_LIMIT]

        category_rows = []
        if categories:
            through = Product.categories.through
            category_rows = list(
                through.objects.filter(category_id__in=[c.pk for c in categories], product__is_active=True)
                .annotate(position=Window(
                    RowNumber(), partition_by=F('category_id'),
                    order_by=[
                        F('product__is_bestseller').desc(), F('product__on_sale').desc(), F('product__name').asc(),
                    ],
                ))
                .filter(position__lte=HOME_TAB_LIMIT)
                .order_by('category_id', 'position')
                .values_list('category_id', 'product_id')
            )
        per_category = {}
        for category_id, product_id in category_rows:
            per_category.setdefault(category_id, []).append(product_id)

        wanted = {*hero_ids, *best_ids, *offer_ids, *(pk for ids in per_category.values() for pk in ids)}
        products = card_queryset().in_bulk(list(wanted)) if wanted else {}

        def pick(ids):
            return [products[pk] for pk in ids if pk in products]

        tabs = [
            {'key': 'best', 'label': 'الأكثر مبيعاً', 'category': None, 'products': pick(best_ids)},
            {'key': 'offers', 'label': 'العروض', 'category': None, 'products': pick(offer_ids)},
        ]
        for category, label in home_category_tabs(categories):
            tabs.append({
                'key': category.slug, 'label': label, 'category': category,
                'products': pick(per_category.get(category.pk, [])),
            })
        honey = []
        for category in categories:
            if HONEY_KEYWORD in normalize_ar(category.name):
                honey = pick(per_category.get(category.pk, []))[:HOME_HONEY_LIMIT]
                break

        posts = [
            {
                'id': post.pk, 'slug': post.slug, 'title': post.title, 'excerpt': post.excerpt,
                'published_at': post.published_at, 'reading_minutes': post.reading_minutes,
                'cover': image_payload(post.cover_renditions, post.title),
            }
            for post in Post.objects.published().order_by('-published_at')[:HOME_POSTS_LIMIT]
        ]
        return Response(HomeSerializer({
            'hero': pick(hero_ids),
            'categories': categories,
            'tabs': tabs,
            'honey': honey,
            'posts': posts,
            'settings': {'whatsapp_number': store.whatsapp_number, 'shipping_note': store.shipping_note},
        }).data)


class SettingsView(PublicReadMixin, APIView):
    @extend_schema(responses=PublicSettingsSerializer)
    def get(self, request):
        return Response(PublicSettingsSerializer(StoreSettings.get_solo()).data)


class CountriesView(PublicReadMixin, APIView):
    @extend_schema(responses=CountrySerializer(many=True))
    def get(self, request):
        countries = Country.objects.filter(is_active=True).prefetch_related(
            Prefetch('cities', queryset=City.objects.filter(is_active=True), to_attr='active_cities'),
        )
        data = [
            {
                'iso2': country.iso2, 'name_ar': country.name_ar, 'dial_code': country.dial_code,
                'mobile_pattern': country.mobile_pattern,
                'cities': [{'id': city.pk, 'name_ar': city.name_ar} for city in country.active_cities],
            }
            for country in countries
        ]
        return Response(CountrySerializer(data, many=True).data)


# --- Catalog -------------------------------------------------------------------------------

def category_queryset():
    return Category.objects.filter(is_active=True).annotate(
        product_count=Count('products', filter=Q(products__is_active=True)),
    )


class CategoryListView(PublicReadMixin, APIView):
    @extend_schema(responses=CategorySerializer(many=True))
    def get(self, request):
        return Response(CategorySerializer(category_queryset(), many=True).data)


class CategoryDetailView(PublicReadMixin, APIView):
    @extend_schema(parameters=[SLUG_PARAMETER], responses=CategorySerializer)
    def get(self, request, slug):
        return Response(CategorySerializer(get_object_or_404(category_queryset(), slug=slug)).data)


@extend_schema(parameters=[
    OpenApiParameter('category', OpenApiTypes.STR, description='Category slug.'),
    OpenApiParameter(
        'ids', OpenApiTypes.STR,
        description=f'Comma-separated product ids (max {LIST_IDS_MAX}); unknown or inactive ids are skipped.',
    ),
    OpenApiParameter('q', OpenApiTypes.STR, description='Arabic-normalised name search (the /search page).'),
    OpenApiParameter('on_sale', OpenApiTypes.BOOL),
    OpenApiParameter('featured', OpenApiTypes.BOOL),
    OpenApiParameter('ordering', OpenApiTypes.STR, enum=list(PRODUCT_ORDERINGS)),
])
class ProductListView(PublicReadMixin, ListAPIView):
    serializer_class = ProductCardSerializer
    pagination_class = ProductPagination

    def get_queryset(self):
        params = self.request.query_params
        queryset = card_queryset()
        if params.get('category'):
            queryset = queryset.filter(categories__slug=params['category'], categories__is_active=True)
        if 'ids' in params:
            ids = []
            for raw in params['ids'].split(',')[:LIST_IDS_MAX]:
                try:
                    ids.append(uuid.UUID(raw.strip()))
                except ValueError:
                    continue
            queryset = queryset.filter(pk__in=ids)
        if 'q' in params:
            query = normalize_ar(params['q'])[:100]
            if len(query) < SEARCH_MIN_LENGTH:
                return queryset.none()
            queryset = queryset.filter(Q(search_name__icontains=query) | Q(search_extra__icontains=query))
        if 'on_sale' in params:
            queryset = queryset.filter(on_sale=as_bool(params['on_sale']))
        if 'featured' in params:
            queryset = queryset.filter(is_featured=as_bool(params['featured']))
        ordering = PRODUCT_ORDERINGS.get(params.get('ordering'), DEFAULT_PRODUCT_ORDERING)
        return queryset.order_by(*ordering, 'pk').distinct()


class ProductSlugsView(PublicReadMixin, APIView):
    @extend_schema(responses=SlugsSerializer)
    def get(self, request):
        return Response(SlugsSerializer({
            'products': active_products().only('slug', 'updated_at').prefetch_related('images').order_by('slug'),
            'categories': Category.objects.filter(is_active=True).only('slug', 'updated_at').order_by('slug'),
        }).data)


def related_products(product, limit=RELATED_LIMIT):
    """
    Admin picks first, then the same primary category, then featured/bestseller filler.
    Each step skips products already chosen; only active, in-stock products qualify.
    """
    base = active_products().filter(in_stock=True).exclude(pk=product.pk)
    steps = [base.filter(pk__in=product.related_products.values('pk')).order_by('-is_bestseller', 'name')]
    if product.primary_category_id:
        steps.append(
            base.filter(categories=product.primary_category_id).order_by('-is_bestseller', '-on_sale', 'name')
        )
    steps.append(
        base.filter(Q(is_featured=True) | Q(is_bestseller=True))
        .order_by('-is_featured', 'featured_order', '-is_bestseller', 'name')
    )
    chosen = []
    for queryset in steps:
        remaining = limit - len(chosen)
        if remaining <= 0:
            break
        chosen += list(queryset.exclude(pk__in=chosen).values_list('pk', flat=True)[:remaining])
    return fetch_in_order(chosen)


class ProductDetailView(PublicReadMixin, APIView):
    @extend_schema(parameters=[SLUG_PARAMETER], responses=ProductDetailSerializer)
    def get(self, request, slug):
        product = get_object_or_404(
            active_products().select_related('primary_category__parent').prefetch_related(
                'images', Prefetch('categories', queryset=Category.objects.filter(is_active=True)),
            ),
            slug=slug,
        )
        counts = dict(
            ProductReview.objects.filter(product=product, status=ProductReview.Status.APPROVED)
            .values('rating').annotate(total=Count('id')).values_list('rating', 'total')
        )
        distribution = {str(stars): counts.get(stars, 0) for stars in range(5, 0, -1)}
        return Response(ProductDetailSerializer(product, context={
            'distribution': distribution, 'related': related_products(product),
        }).data)


@extend_schema(
    parameters=[
        OpenApiParameter('q', OpenApiTypes.STR, required=True),
        OpenApiParameter('limit', OpenApiTypes.INT, description=f'1-{SEARCH_MAX_LIMIT}, default {SEARCH_DEFAULT_LIMIT}.'),
    ],
    responses=SearchResponseSerializer,
)
class ProductSearchView(PublicReadMixin, APIView):
    throttle_classes = [StoreSearchThrottle]

    def get(self, request):
        query = normalize_ar(request.query_params.get('q', ''))[:100]
        try:
            limit = min(max(int(request.query_params.get('limit', SEARCH_DEFAULT_LIMIT)), 1), SEARCH_MAX_LIMIT)
        except (TypeError, ValueError):
            limit = SEARCH_DEFAULT_LIMIT
        if len(query) < SEARCH_MIN_LENGTH:
            return Response({'results': []})

        # Cached after the throttle has counted the call, unlike cache_page, which would bypass it.
        key = f'store:search:{hashlib.sha256(query.encode()).hexdigest()}:{limit}'
        data = cache.get(key)
        if data is None:
            products = (
                card_queryset()
                .filter(Q(search_name__icontains=query) | Q(search_extra__icontains=query))
                .annotate(rank=Case(
                    When(search_name__startswith=query, then=Value(0)),
                    When(search_name__icontains=query, then=Value(1)),
                    default=Value(2),
                    output_field=IntegerField(),
                ))
                .order_by('rank', '-is_bestseller', 'name')[:limit]
            )
            data = {'results': SearchResultSerializer(products, many=True).data}
            cache.set(key, data, SEARCH_CACHE_SECONDS)
        response = Response(data)
        patch_response_headers(response, SEARCH_CACHE_SECONDS)
        return response


# --- Reviews -------------------------------------------------------------------------------

class ProductReviewsView(ListModelMixin, GenericAPIView):
    """
    GET lists approved reviews (public, cacheable); POST submits one for moderation.
    """
    serializer_class = ReviewSerializer
    pagination_class = ReviewPagination
    permission_classes = [AllowAny]
    storefront_catalog_read = True
    allow_customer_scope = True

    def is_post(self):
        return getattr(getattr(self, 'request', None), 'method', None) == 'POST'

    def get_authenticators(self):
        return [OptionalJWTAuthentication()] if self.is_post() else []

    def get_throttles(self):
        return [StoreReviewsThrottle()] if self.is_post() else []

    def get_product(self):
        return get_object_or_404(active_products(), slug=self.kwargs['slug'])

    def get_queryset(self):
        ordering = REVIEW_ORDERINGS.get(self.request.query_params.get('ordering'), REVIEW_ORDERINGS['-created_at'])
        return ProductReview.objects.filter(
            product=self.get_product(), status=ProductReview.Status.APPROVED,
        ).order_by(*ordering)

    @extend_schema(parameters=[
        SLUG_PARAMETER, OpenApiParameter('ordering', OpenApiTypes.STR, enum=list(REVIEW_ORDERINGS)),
    ])
    def get(self, request, slug):
        return self.list(request)

    @extend_schema(parameters=[SLUG_PARAMETER], request=ReviewCreateSerializer, responses={201: ReviewCreatedSerializer})
    def post(self, request, slug):
        product = self.get_product()
        user = request.user if request.user.is_authenticated else None
        serializer = ReviewCreateSerializer(data=request.data, context={'user': user})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        name = data.get('name') or ''
        if user and not name:
            name = ' '.join(filter(None, [user.first_name, f'{user.last_name[:1]}.' if user.last_name else '']))
            name = name or user.email.split('@')[0]
        verified = bool(user) and OrderItem.objects.filter(
            order__user=user, order__status=Order.Status.DELIVERED, product=product,
        ).exists()
        review = ProductReview.objects.create(
            product=product, user=user, rating=data['rating'], name=name[:60], title=data.get('title', ''),
            body=data['body'], is_verified_buyer=verified, ip_hash=hash_ip(client_ip(request)),
        )
        logger.info('review.submitted', extra={
            'review_id': str(review.pk), 'product_id': str(product.pk), 'rating': review.rating,
        })
        return Response(
            ReviewCreatedSerializer({'status': ProductReview.Status.PENDING, 'message': REVIEW_PENDING_MESSAGE}).data,
            status=status.HTTP_201_CREATED,
        )


# --- Cart and orders -----------------------------------------------------------------------

class CartQuoteView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [StoreQuoteThrottle]

    @extend_schema(request=QuoteRequestSerializer, responses=QuoteResponseSerializer)
    def post(self, request):
        serializer = QuoteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(QuoteResponseSerializer(checkout.quote(
            serializer.validated_data['items'], serializer.validated_data['city'],
        )).data)


class OrderCreateView(APIView):
    authentication_classes = [OptionalJWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [StoreOrdersIPThrottle, StoreOrdersPhoneThrottle]
    allow_customer_scope = True

    @extend_schema(
        request=OrderCreateSerializer,
        responses={201: OrderCreatedSerializer, 200: OrderCreatedSerializer},
        description=(
            'Saves the order from database prices and returns the WhatsApp hand-off URL. Retrying the same '
            'idempotency_key with the same body returns the saved order (200); a different body returns '
            '409 idempotency_conflict with context.reference.'
        ),
    )
    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user if request.user.is_authenticated else None
        if not data['items']:
            return error_response('cart_empty', 'Your cart is empty.')

        country, city, phone = checkout.resolve_customer(data)
        lines = checkout.merge_lines(data['items'], StoreSettings.get_solo().order_max_items)
        digest = checkout.request_hash(data, phone=phone, country=country, city=city, lines=lines, user=user)
        try:
            existing = checkout.find_order(data['idempotency_key'])
            if existing is not None:
                return self.replayed(checkout.replay(existing, digest))
            for attempt in range(1, REFERENCE_ATTEMPTS + 1):
                try:
                    order = checkout.place_order(
                        data, phone=phone, country=country, city=city, lines=lines, user=user, digest=digest,
                        ip_hash=hash_ip(client_ip(request)),
                    )
                    break
                except IntegrityError as exc:
                    # A concurrent request with the same key won the insert; answer with its order.
                    winner = checkout.find_order(data['idempotency_key'])
                    if winner is not None:
                        return self.replayed(checkout.replay(winner, digest))
                    # Two orders drew the same reference at once: retry with a fresh one.
                    if 'reference' not in str(exc) or attempt == REFERENCE_ATTEMPTS:
                        raise
        except checkout.CheckoutError as exc:
            return error_response(exc.code, exc.message, status=exc.status, fields=exc.fields, context=exc.context)
        return Response(OrderCreatedSerializer(checkout.order_payload(order)).data, status=status.HTTP_201_CREATED)

    @staticmethod
    def replayed(order):
        return Response(OrderCreatedSerializer(checkout.order_payload(order)).data, status=status.HTTP_200_OK)
