"""
Storefront throttles keyed on the real client.

Next.js server calls (ISR fetches, the SSR search page, NextAuth ``authorize``) all come from the
frontend container, so they prove themselves with ``X-Storefront-Internal: <INTERNAL_API_SECRET>``
and forward the shopper's address in ``X-Storefront-Client-IP``. Both headers are ignored without
the secret, and Caddy strips ``X-Storefront-*`` from public traffic, so they cannot be forged.

The exemption fails closed: only a GET/HEAD catalog read carrying the secret and
``X-Storefront-Purpose: isr`` skips throttling. A server call with the secret but no client IP is
counted in the shared ``store-internal-noip`` bucket instead of its own per-IP bucket.
"""

import hashlib
import hmac
import logging

from django.conf import settings
from rest_framework.throttling import BaseThrottle, SimpleRateThrottle

from apps.accounts.phone import normalize_phone

logger = logging.getLogger(__name__)

INTERNAL_HEADER = 'HTTP_X_STOREFRONT_INTERNAL'
CLIENT_IP_HEADER = 'HTTP_X_STOREFRONT_CLIENT_IP'
PURPOSE_HEADER = 'HTTP_X_STOREFRONT_PURPOSE'
SAFE_READ_METHODS = ('GET', 'HEAD')


def is_internal(request):
    secret = settings.INTERNAL_API_SECRET
    supplied = request.META.get(INTERNAL_HEADER, '')
    return bool(secret) and hmac.compare_digest(supplied.encode(), secret.encode())


def forwarded_client_ip(request):
    """
    The shopper IP forwarded by the storefront server, trusted only alongside the secret.
    """
    if not is_internal(request):
        return ''
    return request.META.get(CLIENT_IP_HEADER, '').strip()


def is_isr_exempt(request, view):
    return (
        request.method in SAFE_READ_METHODS
        and getattr(view, 'storefront_catalog_read', False)
        and request.META.get(PURPOSE_HEADER, '').strip().lower() == 'isr'
        and is_internal(request)
    )


def hash_ip(ip):
    return hashlib.sha256(f'{settings.IP_HASH_SALT}{ip or ""}'.encode()).hexdigest() if ip else ''


def client_ip(request):
    """
    The forwarded IP when the internal secret matches, else DRF's ``NUM_PROXIES``-aware ident.
    """
    return forwarded_client_ip(request) or BaseThrottle().get_ident(request)


class ClientIPMixin:
    def get_ident(self, request):
        return client_ip(request)


class InternalNoIPThrottle(SimpleRateThrottle):
    """
    The finite shared bucket for server calls that carry the secret but forgot the client IP.
    """
    scope = 'store-internal-noip'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': 'shared'}


class StoreIPThrottle(ClientIPMixin, SimpleRateThrottle):
    """
    Per-client-IP throttle for public storefront endpoints, with the fail-closed ISR exemption.
    """
    exempt_isr = True
    _delegate = None

    def allow_request(self, request, view):
        if self.exempt_isr and is_isr_exempt(request, view):
            return True
        if is_internal(request) and not forwarded_client_ip(request):
            logger.warning('throttle.internal_noip', extra={'scope': self.scope})
            self._delegate = InternalNoIPThrottle()
            return self._delegate.allow_request(request, view)
        return super().allow_request(request, view)

    def wait(self):
        if self._delegate is not None:
            return self._delegate.wait()
        return super().wait()

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class StoreSearchThrottle(StoreIPThrottle):
    scope = 'store-search'


class StoreQuoteThrottle(StoreIPThrottle):
    scope = 'store-quote'


class StoreReviewsThrottle(StoreIPThrottle):
    scope = 'store-reviews'


class StoreAgentLookupThrottle(StoreIPThrottle):
    scope = 'store-agent-lookup'
    exempt_isr = False


class StoreOrdersIPThrottle(StoreIPThrottle):
    scope = 'store-orders-ip'


def _order_phone_key(data):
    raw = str(data.get('phone') or '').strip() if hasattr(data, 'get') else ''
    if not raw:
        return ''
    region = str(data.get('country') or 'EG').strip().upper()[:2] or 'EG'
    try:
        return normalize_phone(raw, default_region=region)
    except ValueError:
        return ''.join(ch for ch in raw if ch.isdigit())


class StoreOrdersPhoneThrottle(SimpleRateThrottle):
    """
    Caps orders per normalised phone, whatever IP they come from.
    """
    scope = 'store-orders-phone'

    def get_cache_key(self, request, view):
        if request.method != 'POST':
            return None
        phone = _order_phone_key(request.data)
        if not phone:
            return None
        return self.cache_format % {'scope': self.scope, 'ident': hashlib.sha256(phone.encode()).hexdigest()}


def _login_email(request):
    data = request.data if hasattr(request.data, 'get') else {}
    return str(data.get('email') or data.get('identifier') or '').strip().lower()


class StoreRegisterThrottle(StoreIPThrottle):
    scope = 'store-register'
    exempt_isr = False


class StoreLoginIPThrottle(StoreIPThrottle):
    scope = 'store-login-ip'
    exempt_isr = False


class StoreLoginIdentifierThrottle(ClientIPMixin, SimpleRateThrottle):
    """
    Keyed on (normalised email, client IP), so another IP cannot lock the owner out. Never exempt.
    """
    scope = 'store-login-identifier'

    def get_cache_key(self, request, view):
        email = _login_email(request)
        if not email:
            return None
        ident = hashlib.sha256(f'{email}|{self.get_ident(request)}'.encode()).hexdigest()
        return self.cache_format % {'scope': self.scope, 'ident': ident}


class StoreLoginEmailGlobalThrottle(SimpleRateThrottle):
    """
    Backstop against distributed guessing: one email across all IPs.
    """
    scope = 'store-login-email-global'

    def get_cache_key(self, request, view):
        email = _login_email(request)
        if not email:
            return None
        return self.cache_format % {'scope': self.scope, 'ident': hashlib.sha256(email.encode()).hexdigest()}
