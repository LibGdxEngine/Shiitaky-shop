import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import translation
from rest_framework import serializers

from apps.accounts.models import User, UserStatus
from product.store.models import Order, OrderItem
from product.store.serializers import ProductCardSerializer

PASSWORD_RULE_MESSAGE = 'كلمة السر لازم تكون 8 حروف على الأقل وفيها حرف ورقم'
MAX_WISHLIST_MERGE = 200


class StoreRegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    mobile = serializers.CharField(max_length=32)
    country = serializers.CharField(max_length=2, help_text='ISO 3166-1 alpha-2, e.g. EG.')
    city = serializers.UUIDField(help_text='City id; must belong to the country.')
    address = serializers.CharField(max_length=500)

    def validate(self, attrs):
        password = attrs['password']
        errors = []
        if len(password) < 8 or not re.search(r'[^\W\d_]', password) or not re.search(r'\d', password):
            errors.append(PASSWORD_RULE_MESSAGE)
        candidate = User(email=attrs['email'], first_name=attrs['first_name'], last_name=attrs['last_name'])
        try:
            with translation.override('ar'):
                validate_password(password, user=candidate)
        except DjangoValidationError as exc:
            errors += [message for message in exc.messages if message not in errors]
        if errors:
            raise serializers.ValidationError({'password': errors})
        return attrs


class StoreLoginSerializer(serializers.Serializer):
    # Plain strings: any malformed input must end in the same generic invalid_credentials.
    email = serializers.CharField(required=False, allow_blank=True, max_length=254)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True, trim_whitespace=False)


class StoreTokenUserSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    phone = serializers.CharField(allow_null=True, allow_blank=True)
    status = serializers.ChoiceField(choices=UserStatus.choices)
    first_name = serializers.CharField(allow_blank=True)
    last_name = serializers.CharField(allow_blank=True)


class StoreTokensSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = StoreTokenUserSerializer()


class ProfileSerializer(serializers.Serializer):
    email = serializers.EmailField(read_only=True)
    email_verified = serializers.BooleanField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    mobile = serializers.CharField(read_only=True, allow_blank=True)
    country = serializers.CharField(read_only=True, allow_null=True, help_text='ISO 3166-1 alpha-2.')
    city = serializers.UUIDField(read_only=True, allow_null=True)
    address = serializers.CharField(read_only=True, allow_blank=True)
    signup_method = serializers.CharField(read_only=True, allow_null=True)
    complete = serializers.BooleanField(read_only=True, help_text='Mobile, country, city and address are all set.')


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    mobile = serializers.CharField(max_length=32)
    country = serializers.CharField(max_length=2, help_text='ISO 3166-1 alpha-2, e.g. EG.')
    city = serializers.UUIDField(help_text='City id; must belong to the country.')
    address = serializers.CharField(max_length=500)


class AccountOrderSummarySerializer(serializers.ModelSerializer):
    item_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Order
        fields = ['reference', 'status', 'created_at', 'item_count', 'total']


class AccountOrderItemSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='name_snapshot')
    regular_price = serializers.DecimalField(source='regular_price_snapshot', max_digits=10, decimal_places=2)

    class Meta:
        model = OrderItem
        fields = ['product_id', 'name', 'unit_price', 'regular_price', 'quantity', 'line_total']


class AccountOrderDetailSerializer(serializers.ModelSerializer):
    items = AccountOrderItemSerializer(many=True)

    class Meta:
        model = Order
        fields = [
            'reference', 'status', 'created_at', 'customer_name', 'phone', 'email', 'country_name', 'city_name',
            'address', 'notes', 'items', 'subtotal', 'shipping_fee', 'shipping_waived', 'total',
        ]


class WishlistSerializer(serializers.Serializer):
    product_ids = serializers.ListField(child=serializers.UUIDField())
    products = ProductCardSerializer(many=True)


class WishlistMergeSerializer(serializers.Serializer):
    product_ids = serializers.ListField(
        child=serializers.UUIDField(), allow_empty=True, max_length=MAX_WISHLIST_MERGE,
    )
