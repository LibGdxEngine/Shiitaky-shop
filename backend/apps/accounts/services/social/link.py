"""
Linking Google to a password account whose email was never verified (A2, A7).

Google sign-in refuses such an account and hands back a signed link ticket. The ticket grants
nothing by itself: it only lets an email code be sent to the Google-verified address. Confirming
that code either links Google to the account ("link": it is mine) or takes the account back
from whoever registered the email ("reclaim": wipes their password, sessions, unverified phone
and, through ``account_reclaimed``, their store contact data) before linking.
"""
import logging
from typing import Any, Dict, Optional

from django.core import signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import SocialAccount, User, UserStatus
from apps.accounts.services.email_verification import consume_email_code, issue_email_challenge
from apps.accounts.services.password import INVALID_CODE, INVALID_CODE_MESSAGE
from apps.accounts.signals import account_reclaimed

logger = logging.getLogger(__name__)

LINK_TICKET_SALT = "social-link"
LINK_TICKET_MAX_AGE = 15 * 60
LINK_REQUEST_MESSAGE = "لو الطلب صحيح، هيوصلك كود على الإيميل"
MODE_LINK = "link"
MODE_RECLAIM = "reclaim"


def make_link_ticket(user: User, identity) -> str:
    return signing.dumps(
        {
            "uid": str(user.id),
            "provider": identity.provider,
            "puid": identity.provider_user_id,
            "email": identity.email,
        },
        salt=LINK_TICKET_SALT,
    )


def read_link_ticket(ticket: str) -> Optional[Dict[str, Any]]:
    """
    The ticket payload, or None when it is missing, tampered with or older than 15 minutes.
    """
    if not ticket:
        return None
    try:
        payload = signing.loads(ticket, salt=LINK_TICKET_SALT, max_age=LINK_TICKET_MAX_AGE)
    except signing.BadSignature:  # SignatureExpired is a subclass
        return None
    if not isinstance(payload, dict) or not all(payload.get(key) for key in ("uid", "provider", "puid", "email")):
        return None
    return payload


def _ticket_user(payload: Optional[Dict[str, Any]]) -> Optional[User]:
    if not payload:
        return None
    user = User.objects.filter(pk=payload["uid"], email__iexact=payload["email"]).first()
    if user is None or not user.is_active or user.status in (UserStatus.BLOCKED, UserStatus.DELETION_PENDING):
        return None
    return user


def request_link_code(ticket: str) -> Dict[str, str]:
    """
    Emails a VERIFY_EMAIL code to the ticket's address. Always the same response.
    """
    user = _ticket_user(read_link_ticket(ticket))
    if user is not None:
        issue_email_challenge(user)
        logger.info("auth.social_link_code_requested", extra={"user_id": str(user.id)})
    return {"message": LINK_REQUEST_MESSAGE}


def confirm_link(ticket: str, code: str, mode: str) -> User:
    """
    Verifies the emailed code, then links (or reclaims and links) atomically. Every failure
    raises the same generic error.
    """
    payload = read_link_ticket(ticket)
    user = _ticket_user(payload)
    if user is None or mode not in (MODE_LINK, MODE_RECLAIM):
        raise ValidationError(INVALID_CODE_MESSAGE, code=INVALID_CODE)

    # Outside the atomic block below, so a wrong attempt is counted even though nothing links.
    consume_email_code(user, code)

    try:
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=user.pk)
            fields = ["email_verified_at", "updated_at"]
            user.email_verified_at = timezone.now()
            if user.status == UserStatus.PENDING:
                user.status = UserStatus.ACTIVE
                fields.append("status")
            if mode == MODE_RECLAIM:
                user.set_unusable_password()
                user.token_version += 1  # revokes every existing session
                fields += ["password", "token_version"]
                if user.phone and user.phone_verified_at is None:
                    user.phone = None
                    fields.append("phone")
            user.save(update_fields=fields)
            if mode == MODE_RECLAIM:
                # Synchronous and unguarded: a failing receiver rolls the reclaim back.
                account_reclaimed.send(sender=User, user=user)
            SocialAccount.objects.create(
                user=user,
                provider=payload["provider"],
                provider_user_id=payload["puid"],
                email=payload["email"],
            )
    except IntegrityError as exc:
        raise ValidationError(INVALID_CODE_MESSAGE, code=INVALID_CODE) from exc

    event = "auth.account_reclaimed" if mode == MODE_RECLAIM else "auth.social_linked"
    logger.info(event, extra={"user_id": str(user.id)})
    return user
