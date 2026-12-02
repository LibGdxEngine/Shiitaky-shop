"""
Throttles for the account recovery and email-ownership endpoints (rates in REST_FRAMEWORK).
"""
from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle


class AuthPasswordThrottle(SimpleRateThrottle):
    """
    Per client IP and per endpoint, so forgot, verify and resend each get their own budget.
    """
    scope = "auth-password"

    def get_cache_key(self, request, view):
        ident = f"{type(view).__name__}:{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class EmailVerifyRequestThrottle(UserRateThrottle):
    scope = "auth-email-verify-request"


class EmailVerifyRequestDailyThrottle(UserRateThrottle):
    scope = "auth-email-verify-request-day"


class EmailVerifyConfirmThrottle(UserRateThrottle):
    scope = "auth-email-verify-confirm"


class TicketUserMixin:
    """
    Keys the anonymous link-ticket endpoints on the ticket's user id, sharing the bucket that
    UserRateThrottle uses for that user, so the email-verify caps hold across both flows.
    A missing or invalid ticket is keyed on the client IP instead.
    """

    def get_cache_key(self, request, view):
        from apps.accounts.services.social.link import read_link_ticket

        data = request.data if hasattr(request.data, "get") else {}
        payload = read_link_ticket(str(data.get("ticket") or ""))
        ident = payload["uid"] if payload else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class LinkRequestThrottle(TicketUserMixin, SimpleRateThrottle):
    scope = "auth-email-verify-request"


class LinkRequestDailyThrottle(TicketUserMixin, SimpleRateThrottle):
    scope = "auth-email-verify-request-day"


class LinkConfirmThrottle(TicketUserMixin, SimpleRateThrottle):
    scope = "auth-email-verify-confirm"
