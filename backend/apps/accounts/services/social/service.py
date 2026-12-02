import logging
from typing import Any, Dict, Tuple

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import SocialAccount, User, UserStatus
from apps.accounts.selectors import get_social_account

from ..authentication import issue_tokens_for_user
from .base import SocialAuthError, SocialIdentity, SocialLinkRequiresPasswordError
from .link import make_link_ticket
from .registry import get_verifier

logger = logging.getLogger(__name__)


def authenticate_with_social_provider(*, provider: str, token: str) -> Dict[str, Any]:
    """
    Verifies a provider token, resolves it to a local user, and issues the standard
    access/refresh pair so social sign-in returns the same envelope as password login.
    """
    identity = get_verifier(provider)(token)

    try:
        with transaction.atomic():
            user, created = _resolve_user(identity)
    except IntegrityError:
        # Concurrent first sign-in won the race; the account now exists.
        with transaction.atomic():
            user, created = _resolve_user(identity)

    tokens = issue_tokens_for_user(user, allow_phone_onboarding=True)
    tokens["created"] = created
    tokens["requires_phone"] = not user.phone
    return tokens


def _resolve_user(identity: SocialIdentity) -> Tuple[User, bool]:
    social_account = get_social_account(identity.provider, identity.provider_user_id)

    if social_account:
        _assert_can_sign_in(social_account.user)
        social_account.email = identity.email
        social_account.last_login_at = timezone.now()
        social_account.save(update_fields=["email", "last_login_at"])
        return social_account.user, False

    user = User.objects.filter(email__iexact=identity.email).first()
    created = False

    if user:
        # Blocked or inactive users get 401 before the link rule is even considered (A4).
        _assert_can_sign_in(user)
        if user.email_verified_at is None and user.has_usable_password():
            # Whoever registered this email never proved it, so they may not be its owner:
            # refuse the auto-link and change nothing. The ticket only allows an email code.
            logger.info("auth.social_link_refused", extra={"user_id": str(user.id)})
            raise SocialLinkRequiresPasswordError(make_link_ticket(user, identity))
        _mark_email_verified(user)
    else:
        user = User.objects.create_social_user(
            email=identity.email,
            first_name=identity.first_name,
            last_name=identity.last_name,
            avatar_url=identity.avatar_url or None,
            status=UserStatus.ACTIVE,
            email_verified_at=timezone.now(),
        )
        created = True

    SocialAccount.objects.create(
        user=user,
        provider=identity.provider,
        provider_user_id=identity.provider_user_id,
        email=identity.email,
        last_login_at=timezone.now(),
    )
    return user, created


def _assert_can_sign_in(user: User) -> None:
    if not user.is_active:
        raise SocialAuthError("This account is inactive.")
    if user.status == UserStatus.BLOCKED:
        raise SocialAuthError("This account is blocked. Please contact support.")
    if user.status == UserStatus.DELETION_PENDING:
        raise SocialAuthError("This account is currently scheduled for deletion.")


def _mark_email_verified(user: User) -> None:
    """
    The provider vouches for the email, which also clears a signup that never finished.
    """
    updated_fields = []

    if not user.email_verified_at:
        user.email_verified_at = timezone.now()
        updated_fields.append("email_verified_at")

    if user.status == UserStatus.PENDING:
        user.status = UserStatus.ACTIVE
        updated_fields.append("status")

    if updated_fields:
        user.save(update_fields=[*updated_fields, "updated_at"])
