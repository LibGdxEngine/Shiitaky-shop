import logging
import uuid
from typing import Any, Dict
from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.utils import timezone
from apps.accounts.models import User, UserStatus, VerificationChannel, VerificationPurpose
from apps.accounts.selectors import get_challenge_by_id, get_user_by_identifier
from apps.accounts.services.delivery import deliver_challenge
from apps.accounts.services.verification import (
    compute_code_digest,
    create_verification_challenge,
    generate_otp_code,
    resend_verification_challenge,
    verify_challenge_code,
)

logger = logging.getLogger(__name__)

PASSWORD_RESET_SALT = "mobser.accounts.password_reset"
PASSWORD_RESET_TOKEN_MAX_AGE = 600  # 10 minutes
PASSWORD_RESET_EXPIRES_MINUTES = 5

FORGOT_MESSAGE = "If an account exists, verification instructions were sent."
RESEND_MESSAGE = "لو الطلب صحيح، هيوصلك كود جديد"
# Every verify failure (unknown or decoy id, wrong purpose, used, expired, attempts, wrong code)
# collapses into this one message, so a decoy challenge_id is indistinguishable from a real one.
INVALID_CODE_MESSAGE = "الكود غير صحيح أو انتهت صلاحيته"
INVALID_CODE = "invalid_or_expired"


def _even_out_timing() -> None:
    """
    Runs the same code-hashing work as the real path when there is nothing to send.
    """
    compute_code_digest(generate_otp_code())


def _reset_destination(user: User):
    """
    WhatsApp for a verified phone when the provider is configured, otherwise email.
    """
    if user.phone and user.phone_verified_at and settings.WHATSAPP_PROVIDER_CONFIGURED:
        return VerificationChannel.WHATSAPP, user.phone
    return VerificationChannel.EMAIL, user.email


def initiate_password_reset(identifier: str) -> Dict[str, Any]:
    """
    Begins password recovery. The response is identical whether or not the account exists:
    an unknown identifier gets a random challenge_id that is stored nowhere.
    """
    user = get_user_by_identifier(identifier)

    if user and user.status != UserStatus.BLOCKED:
        channel, destination = _reset_destination(user)
        challenge, plain_code = create_verification_challenge(
            user=user,
            purpose=VerificationPurpose.PASSWORD_RESET,
            destination=destination,
            channel=channel,
            expires_minutes=PASSWORD_RESET_EXPIRES_MINUTES,
        )
        challenge_id = str(challenge.id)
        deliver_challenge(challenge, plain_code)
        logger.info("Password reset challenge %s created for user %s", challenge_id, user.id)
    else:
        _even_out_timing()
        challenge_id = str(uuid.uuid4())

    return {"message": FORGOT_MESSAGE, "challenge_id": challenge_id}


def resend_password_reset(challenge_id: str) -> Dict[str, Any]:
    """
    Resends a reset code only when allowed. Unknown ids, decoys, other purposes, cooldown and
    limit cases all get the same response, so this endpoint never confirms that an id is real.
    """
    challenge = get_challenge_by_id(challenge_id)
    sent = False
    if (
        challenge is not None
        and challenge.purpose == VerificationPurpose.PASSWORD_RESET
        and challenge.user.status != UserStatus.BLOCKED
    ):
        try:
            challenge, plain_code = resend_verification_challenge(challenge_id=str(challenge.id))
        except ValidationError:
            pass
        else:
            deliver_challenge(challenge, plain_code)
            sent = True
    if not sent:
        _even_out_timing()
    return {"message": RESEND_MESSAGE, "expires_in": PASSWORD_RESET_EXPIRES_MINUTES * 60}


def verify_password_reset_code(challenge_id: str, code: str) -> str:
    """
    Validates the reset code and returns a short-lived, signed reset_token. An email-channel code
    proves the address, so it also marks the email verified.
    """
    try:
        challenge = verify_challenge_code(
            challenge_id=challenge_id,
            code=code,
            expected_purpose=VerificationPurpose.PASSWORD_RESET,
        )
    except ValidationError as exc:
        raise ValidationError(INVALID_CODE_MESSAGE, code=INVALID_CODE) from exc
    user = challenge.user

    if (
        challenge.channel == VerificationChannel.EMAIL
        and challenge.destination.lower() == user.email.lower()
        and not user.email_verified_at
    ):
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at", "updated_at"])

    payload = {
        "user_id": str(user.id),
        "token_version": user.token_version,
        "challenge_id": str(challenge.id),
        "timestamp": timezone.now().isoformat(),
    }
    signer = signing.TimestampSigner(salt=PASSWORD_RESET_SALT)
    return signer.sign_object(payload)


def reset_password_with_token(reset_token: str, new_password: str) -> User:
    """
    Validates reset_token and updates user's password.
    Increments token_version to invalidate all existing sessions.
    """
    if not new_password or len(new_password) < 8:
        raise ValidationError("Password must be at least 8 characters long.")

    signer = signing.TimestampSigner(salt=PASSWORD_RESET_SALT)
    try:
        payload = signer.unsign_object(reset_token, max_age=PASSWORD_RESET_TOKEN_MAX_AGE)
    except (signing.BadSignature, signing.SignatureExpired) as exc:
        raise ValidationError("Password reset token is invalid or has expired.") from exc

    user_id = payload.get("user_id")
    token_version = payload.get("token_version")

    user = User.objects.filter(id=user_id).first()
    if not user:
        raise ValidationError("User associated with this token does not exist.")

    if user.token_version != token_version:
        raise ValidationError("This password reset token is no longer valid.")

    user.set_password(new_password)
    user.token_version += 1
    user.save(update_fields=["password", "token_version", "updated_at"])
    logger.info("Password successfully reset for user %s", user.id)
    return user


def change_password(user: User, old_password: str, new_password: str) -> None:
    """
    Changes password for an authenticated user and increments token_version.
    """
    if not user.check_password(old_password):
        raise ValidationError("Current password is incorrect.")

    if not new_password or len(new_password) < 8:
        raise ValidationError("New password must be at least 8 characters long.")

    user.set_password(new_password)
    user.token_version += 1
    user.save(update_fields=["password", "token_version", "updated_at"])
    logger.info("Password changed by authenticated user %s", user.id)
