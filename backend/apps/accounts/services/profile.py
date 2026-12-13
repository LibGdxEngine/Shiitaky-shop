import logging
from typing import Optional
from django.core.exceptions import ValidationError
from apps.accounts.models import User
from apps.accounts.selectors import is_email_available

logger = logging.getLogger(__name__)


def update_profile(
    user: User,
    *,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    bio: Optional[str] = None,
    avatar_url: Optional[str] = None,
) -> User:
    update_fields = []
    if first_name is not None:
        user.first_name = first_name
        update_fields.append("first_name")
    if last_name is not None:
        user.last_name = last_name
        update_fields.append("last_name")
    if bio is not None:
        user.bio = bio
        update_fields.append("bio")
    if avatar_url is not None:
        user.avatar_url = avatar_url
        update_fields.append("avatar_url")

    if update_fields:
        update_fields.append("updated_at")
        user.save(update_fields=update_fields)

    return user


def change_email(user: User, new_email: str, password: str) -> User:
    """
    Updates user email after verifying password.
    Resets email_verified_at to None since email ownership is not yet independently verified.
    Bumps token_version.
    """
    if not user.check_password(password):
        raise ValidationError("Current password is required to change email.")

    clean_email = new_email.strip().lower()
    if clean_email == user.email.lower():
        raise ValidationError("New email must be different from current email.")

    if not is_email_available(clean_email, exclude_user_id=user.id):
        raise ValidationError("This email address is already in use.")

    user.email = clean_email
    user.email_verified_at = None
    user.token_version += 1
    user.save(update_fields=["email", "email_verified_at", "token_version", "updated_at"])

    logger.info("Email updated for user %s", user.id)
    return user
