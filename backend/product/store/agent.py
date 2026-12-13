"""
Customer lookup for the Mudrik chat agent («فادية»): phone number in, that customer's recent orders
out, so the agent can answer "where is my order?" from real data.

The endpoint is server-to-server. Mudrik proves itself with MUDRIK_LOOKUP_TOKEN, sent as an X-Api-Key
header or a ``token`` query parameter. With no token configured the endpoint answers 404, as if it
did not exist. The response leaves out the address, email and anything else the agent does not need.
"""

import hmac

from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.phone import normalize_phone
from core.api_errors import error_response
from product.store import whatsapp
from product.store.models import Order
from product.store.throttles import StoreAgentLookupThrottle

RECENT_ORDERS = 5


def _token_matches(request):
    expected = settings.MUDRIK_LOOKUP_TOKEN
    supplied = request.headers.get('X-Api-Key') or request.query_params.get('token') or ''
    return bool(expected and supplied) and hmac.compare_digest(supplied.encode(), expected.encode())


def _normalize_lookup_phone(raw):
    """
    Mudrik sends +201012345678 with the + encoded as %2B. If a caller forgets to encode it, the +
    arrives as a space, so a bare international number is retried with the + restored.
    """
    raw = raw.strip()
    candidates = [raw]
    digits = ''.join(ch for ch in raw if ch.isdigit())
    if digits and not raw.startswith('+'):
        candidates.append(f'+{digits}')
    for candidate in candidates:
        try:
            return normalize_phone(candidate, default_region='EG')
        except ValueError:
            continue
    return ''


def _order_payload(order):
    return {
        'reference': order.reference,
        'status': order.status,
        'status_label': order.get_status_display(),
        'placed_at': order.created_at.isoformat(),
        'city': order.city_name,
        'total': whatsapp.money(order.total),
        'currency': whatsapp.CURRENCY,
        'items': [{'name': item.name_snapshot, 'quantity': item.quantity} for item in order.items.all()],
    }


@extend_schema(exclude=True)
class CustomerLookupView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [StoreAgentLookupThrottle]

    def get(self, request):
        if not settings.MUDRIK_LOOKUP_TOKEN:
            return error_response('not_found', 'The requested resource was not found.', status=status.HTTP_404_NOT_FOUND)
        if not _token_matches(request):
            return error_response(
                'not_authenticated', 'Authentication is required.', status=status.HTTP_401_UNAUTHORIZED,
            )

        phone = _normalize_lookup_phone(request.query_params.get('phone') or '')
        if not phone:
            return error_response('invalid_phone', 'Enter a valid phone number.', fields={'phone': ['Invalid phone number.']})

        orders = list(
            Order.objects.filter(phone=phone).prefetch_related('items').order_by('-created_at')[:RECENT_ORDERS]
        )
        if not orders:
            return error_response('not_found', 'No customer with this phone number.', status=status.HTTP_404_NOT_FOUND)

        return Response({
            'phone': phone,
            'name': orders[0].customer_name,
            'orders': [_order_payload(order) for order in orders],
        })
