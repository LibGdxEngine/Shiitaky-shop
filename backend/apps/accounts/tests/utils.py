import re
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from apps.accounts.models import User

SEND_EMAIL = "apps.notifications.tasks.send_email.delay"
SEND_WHATSAPP = "apps.messaging.tasks.send_verification_message.delay"
GOOGLE_ENABLED = {"google": {"client_id": "test-client-id.apps.googleusercontent.com"}}
VERIFY_TARGET = "apps.accounts.services.social.google.google_id_token.verify_oauth2_token"


def google_claims(**overrides):
    claims = {
        "iss": "https://accounts.google.com",
        "sub": "google-sub-123",
        "email": "social@example.com",
        "email_verified": True,
        "given_name": "Social",
        "family_name": "User",
    }
    claims.update(overrides)
    return claims


def emailed_code(send_email_mock):
    """
    The 6-digit code from the most recent mocked ``send_email.delay(to, subject, body, ...)``.
    """
    body = send_email_mock.call_args.args[2]
    return re.search(r"\b(\d{6})\b", body).group(1)


def age(user, minutes=5):
    User.objects.filter(pk=user.pk).update(created_at=timezone.now() - timedelta(minutes=minutes))
    user.refresh_from_db()
    return user


class ClearCacheMixin:
    """
    Throttle history lives in the default cache; start and end every test empty.
    """

    def setUp(self):
        super().setUp()
        cache.clear()
        self.addCleanup(cache.clear)
