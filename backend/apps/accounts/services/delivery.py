"""
The one place that sends a verification code. Codes are only ever emailed.
"""
import logging

from django.db import transaction

from apps.accounts.models import VerificationChannel, VerificationPurpose

logger = logging.getLogger(__name__)

EMAIL_SUBJECTS = {
    VerificationPurpose.PASSWORD_RESET: "كود استرجاع كلمة السر — شيتاكي",
    VerificationPurpose.VERIFY_EMAIL: "كود تأكيد الإيميل — شيتاكي",
}
DEFAULT_EMAIL_SUBJECT = "كود التحقق — شيتاكي"
EMAIL_BODY = (
    "الكود بتاعك: {code}\n"
    "الكود صالح لمدة {minutes} دقيقة ولمرة واحدة بس.\n"
    "لو ماطلبتش الكود ده، تجاهل الرسالة دي ومحدش هيقدر يدخل حسابك من غيره."
)


def _email_content(challenge, code):
    subject = EMAIL_SUBJECTS.get(challenge.purpose, DEFAULT_EMAIL_SUBJECT)
    sent_at = challenge.last_sent_at or challenge.created_at
    minutes = max(1, round((challenge.expires_at - sent_at).total_seconds() / 60))
    return subject, EMAIL_BODY.format(code=code, minutes=minutes)


def deliver_challenge(challenge, code: str) -> None:
    """
    Enqueues the code after the surrounding transaction commits; a down broker is logged, not raised.
    """
    challenge_id = str(challenge.id)

    if challenge.channel != VerificationChannel.EMAIL:
        # Legacy non-email challenges (old WhatsApp rows) have no delivery path any more.
        logger.warning("Verification challenge %s is not an email challenge; not sent.", challenge_id)
        return

    from apps.notifications.tasks import send_email

    to = challenge.destination
    subject, body = _email_content(challenge, code)
    prefix = "pwreset" if challenge.purpose == VerificationPurpose.PASSWORD_RESET else "otp"
    key = f"{prefix}-{challenge_id}-{challenge.resend_count}"
    transaction.on_commit(
        lambda: send_email.delay(to, subject, body, idempotency_key=key), robust=True,
    )
