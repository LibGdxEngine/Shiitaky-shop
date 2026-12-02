"""
Email ownership proof: a VERIFY_EMAIL code sent by email, looked up by user, never by a
client-supplied challenge id. A user has at most one live code at a time.
"""
import logging
from datetime import timedelta
from typing import Any, Dict

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import (
    User,
    VerificationChallenge,
    VerificationChannel,
    VerificationPurpose,
)
from apps.accounts.services.delivery import deliver_challenge
from apps.accounts.services.password import INVALID_CODE, INVALID_CODE_MESSAGE
from apps.accounts.services.verification import create_verification_challenge, verify_challenge_code

logger = logging.getLogger(__name__)

EMAIL_VERIFY_EXPIRES_MINUTES = 10
EMAIL_VERIFY_MIN_ACCOUNT_AGE = timedelta(minutes=2)


def issue_email_challenge(user: User) -> VerificationChallenge:
    """
    Retires any unconsumed VERIFY_EMAIL code for the user and sends a fresh one to their email.
    """
    with transaction.atomic():
        VerificationChallenge.objects.filter(
            user=user, purpose=VerificationPurpose.VERIFY_EMAIL, consumed_at__isnull=True,
        ).update(consumed_at=timezone.now())
        challenge, plain_code = create_verification_challenge(
            user=user,
            purpose=VerificationPurpose.VERIFY_EMAIL,
            destination=user.email,
            channel=VerificationChannel.EMAIL,
            expires_minutes=EMAIL_VERIFY_EXPIRES_MINUTES,
        )
        deliver_challenge(challenge, plain_code)
    return challenge


def consume_email_code(user: User, code: str) -> VerificationChallenge:
    """
    Checks ``code`` against the user's single live VERIFY_EMAIL challenge. Every failure raises
    the same generic error. Must run outside an enclosing atomic block that could roll back,
    so a wrong attempt is always counted.
    """
    challenge = (
        VerificationChallenge.objects
        .filter(user=user, purpose=VerificationPurpose.VERIFY_EMAIL, consumed_at__isnull=True)
        .order_by("-created_at")
        .first()
    )
    if challenge is None or challenge.destination.lower() != user.email.lower():
        raise ValidationError(INVALID_CODE_MESSAGE, code=INVALID_CODE)
    try:
        return verify_challenge_code(
            challenge_id=str(challenge.id), code=code, expected_purpose=VerificationPurpose.VERIFY_EMAIL,
        )
    except ValidationError as exc:
        raise ValidationError(INVALID_CODE_MESSAGE, code=INVALID_CODE) from exc


def request_email_verification(user: User) -> Dict[str, Any]:
    if user.email_verified_at:
        raise ValidationError("الإيميل ده متأكد بالفعل.", code="already_verified")
    if timezone.now() - user.created_at < EMAIL_VERIFY_MIN_ACCOUNT_AGE:
        raise ValidationError("استنى دقيقتين بعد إنشاء الحساب وبعدها اطلب الكود.", code="too_soon")
    issue_email_challenge(user)
    logger.info("auth.email_verify_requested", extra={"user_id": str(user.id)})
    return {"expires_in": EMAIL_VERIFY_EXPIRES_MINUTES * 60}


def confirm_email_verification(user: User, code: str) -> User:
    consume_email_code(user, code)
    user.email_verified_at = timezone.now()
    user.save(update_fields=["email_verified_at", "updated_at"])
    logger.info("auth.email_verified", extra={"user_id": str(user.id)})
    return user
