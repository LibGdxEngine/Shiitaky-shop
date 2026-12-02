"""
Storefront customer accounts, built on ``apps.accounts``.

Shoppers sign in with email only. Their mobile lives on ``CustomerProfile`` (never the unique
``User.phone``), so their tokens carry the restricted ``phone_onboarding`` scope; every view here
opts in with ``allow_customer_scope``. Logs carry user ids only, never email, phone or address.
"""

import logging

from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import VersionedJWTAuthentication
from apps.accounts.models import User, UserStatus
from apps.accounts.selectors import is_email_available
from apps.accounts.services.authentication import (
    PhoneVerificationRequiredError,
    assert_account_eligible,
    issue_tokens_for_user,
)
from apps.common.pagination import StandardResultsSetPagination
from core.api_errors import error_response
from product.store import checkout
from product.store.account.serializers import (
    AccountOrderDetailSerializer,
    AccountOrderSummarySerializer,
    StoreLoginSerializer,
    ProfileSerializer,
    ProfileUpdateSerializer,
    StoreRegisterSerializer,
    StoreTokensSerializer,
    WishlistMergeSerializer,
    WishlistSerializer,
)
from product.store.models import CustomerProfile, Order, Product, WishlistItem
from product.store.throttles import (
    StoreLoginEmailGlobalThrottle,
    StoreLoginIdentifierThrottle,
    StoreLoginIPThrottle,
    StoreRegisterThrottle,
)

logger = logging.getLogger(__name__)

ACCOUNT_UNAVAILABLE_MESSAGE = 'تعذر إنشاء الحساب بالبيانات دي — جرّب تسجيل الدخول أو استرجاع كلمة السر'
INVALID_CREDENTIALS_MESSAGE = 'الإيميل أو كلمة السر غير صحيحة'
PRODUCT_ID_PARAMETER = OpenApiParameter('product_id', OpenApiTypes.UUID, OpenApiParameter.PATH)
REFERENCE_PARAMETER = OpenApiParameter('reference', OpenApiTypes.STR, OpenApiParameter.PATH)


def resolve_contact(data):
    """
    Country/city pair and mobile, validated exactly like checkout; errors keyed on ``mobile``.
    """
    try:
        return checkout.resolve_customer({'country': data['country'], 'city': data['city'], 'phone': data['mobile']})
    except ValidationError as exc:
        detail = dict(exc.detail)
        if 'phone' in detail:
            detail['mobile'] = detail.pop('phone')
        raise ValidationError(detail) from exc


class CustomerViewMixin:
    """
    Bearer JWT only (no session, so no CSRF), signed in, and open to the shopper token scope.
    """
    authentication_classes = [VersionedJWTAuthentication]
    permission_classes = [IsAuthenticated]
    allow_customer_scope = True


# --- Register and login --------------------------------------------------------------------

class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [StoreRegisterThrottle]

    @extend_schema(request=StoreRegisterSerializer, responses={201: StoreTokensSerializer})
    def post(self, request):
        serializer = StoreRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        country, city, mobile = resolve_contact(data)

        email = data['email'].strip().lower()
        if not is_email_available(email):
            return error_response('account_unavailable', ACCOUNT_UNAVAILABLE_MESSAGE)
        try:
            with transaction.atomic():
                user = User.objects.create_customer_user(
                    email, data['password'], first_name=data['first_name'].strip(),
                    last_name=data['last_name'].strip(),
                )
                CustomerProfile.objects.create(
                    user=user, mobile=mobile, country=country, city=city, address=data['address'].strip(),
                    signup_method=CustomerProfile.SignupMethod.EMAIL,
                )
        except IntegrityError:
            # A concurrent registration took the email between the check and the insert.
            return error_response('account_unavailable', ACCOUNT_UNAVAILABLE_MESSAGE)
        logger.info('store.account_registered', extra={'user_id': str(user.pk)})
        tokens = issue_tokens_for_user(user, allow_phone_onboarding=True)
        return Response(StoreTokensSerializer(tokens).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [StoreLoginIdentifierThrottle, StoreLoginIPThrottle, StoreLoginEmailGlobalThrottle]

    @extend_schema(request=StoreLoginSerializer, responses={200: StoreTokensSerializer})
    def post(self, request):
        serializer = StoreLoginSerializer(data=request.data)
        user, reason = None, 'invalid_input'
        if serializer.is_valid():
            user, reason = self.authenticate(request, serializer.validated_data)
        if user is None:
            logger.info('auth.store_login.failed', extra={'reason': reason})
            return error_response('invalid_credentials', INVALID_CREDENTIALS_MESSAGE)
        tokens = issue_tokens_for_user(user, allow_phone_onboarding=True)
        return Response(StoreTokensSerializer(tokens).data)

    @staticmethod
    def authenticate(request, data):
        email = (data.get('email') or '').strip()
        password = data.get('password') or ''
        if '@' not in email or not password:
            return None, 'not_an_email'  # email only: a mobile number never signs in here
        user = authenticate(request, identifier=email, password=password)
        if user is None:
            if not User.objects.filter(email__iexact=email).exists():
                User().set_password(password)  # same hashing cost as a wrong password
            return None, 'bad_credentials'
        if user.status != UserStatus.ACTIVE:
            return None, 'inactive'
        try:
            assert_account_eligible(user, allow_phone_onboarding=True)
        except (DjangoValidationError, PhoneVerificationRequiredError):
            return None, 'ineligible'
        return user, None


# --- Profile -------------------------------------------------------------------------------

def profile_payload(user):
    profile = CustomerProfile.objects.select_related('country').filter(user=user).first()
    return {
        'email': user.email,
        'email_verified': user.email_verified_at is not None,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'mobile': profile.mobile if profile else '',
        'country': profile.country.iso2 if profile and profile.country else None,
        'city': profile.city_id if profile else None,
        'address': profile.address if profile else '',
        'signup_method': profile.signup_method if profile else None,
        'complete': bool(profile and profile.is_complete),
    }


class ProfileView(CustomerViewMixin, APIView):
    @extend_schema(responses=ProfileSerializer)
    def get(self, request):
        return Response(ProfileSerializer(profile_payload(request.user)).data)

    @extend_schema(request=ProfileUpdateSerializer, responses=ProfileSerializer)
    def put(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        country, city, mobile = resolve_contact(data)
        user = request.user
        with transaction.atomic():
            user.first_name = data['first_name'].strip()
            user.last_name = data['last_name'].strip()
            user.save(update_fields=['first_name', 'last_name', 'updated_at'])
            method = (
                CustomerProfile.SignupMethod.GOOGLE
                if user.social_accounts.exists() and not user.has_usable_password()
                else CustomerProfile.SignupMethod.EMAIL
            )
            CustomerProfile.objects.update_or_create(
                user=user,
                defaults={'mobile': mobile, 'country': country, 'city': city, 'address': data['address'].strip()},
                create_defaults={
                    'mobile': mobile, 'country': country, 'city': city, 'address': data['address'].strip(),
                    'signup_method': method,
                },
            )
        return Response(ProfileSerializer(profile_payload(user)).data)


# --- Orders --------------------------------------------------------------------------------

class AccountOrderListView(CustomerViewMixin, ListAPIView):
    serializer_class = AccountOrderSummarySerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .annotate(item_count=Sum('items__quantity'))
            .order_by('-created_at')
        )


class AccountOrderDetailView(CustomerViewMixin, APIView):
    @extend_schema(parameters=[REFERENCE_PARAMETER], responses=AccountOrderDetailSerializer)
    def get(self, request, reference):
        order = get_object_or_404(
            Order.objects.prefetch_related('items'), user=request.user, reference=reference,
        )
        return Response(AccountOrderDetailSerializer(order).data)


# --- Wishlist ------------------------------------------------------------------------------

def wishlist_payload(user):
    items = (
        WishlistItem.objects.filter(user=user, product__is_active=True)
        .select_related('product__primary_category').prefetch_related('product__images')
    )
    products = [item.product for item in items]
    return WishlistSerializer({'product_ids': [product.pk for product in products], 'products': products}).data


class WishlistView(CustomerViewMixin, APIView):
    @extend_schema(responses=WishlistSerializer)
    def get(self, request):
        return Response(wishlist_payload(request.user))


class WishlistMergeView(CustomerViewMixin, APIView):
    @extend_schema(request=WishlistMergeSerializer, responses=WishlistSerializer)
    def post(self, request):
        """
        Stores the union of the saved wishlist and ``product_ids``; unknown or inactive ids are dropped.
        """
        serializer = WishlistMergeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ids = set(serializer.validated_data['product_ids'])
        products = Product.objects.filter(pk__in=ids, is_active=True)
        WishlistItem.objects.bulk_create(
            [WishlistItem(user=request.user, product=product) for product in products], ignore_conflicts=True,
        )
        return Response(wishlist_payload(request.user))


class WishlistItemView(CustomerViewMixin, APIView):
    @extend_schema(parameters=[PRODUCT_ID_PARAMETER], request=None, responses=WishlistSerializer)
    def put(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id, is_active=True)
        WishlistItem.objects.get_or_create(user=request.user, product=product)
        return Response(wishlist_payload(request.user))

    @extend_schema(parameters=[PRODUCT_ID_PARAMETER], request=None, responses=WishlistSerializer)
    def delete(self, request, product_id):
        WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
        return Response(wishlist_payload(request.user))
