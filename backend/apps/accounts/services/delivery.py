"""
The one place that sends a verification code. It dispatches on the challenge's channel, so no
call site picks WhatsApp or email by itself and a resend always uses the original channel.
"""
from django.db import transaction

from apps.accounts.models import VerificationChannel, VerificationPurpose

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

    if challenge.channel == VerificationChannel.EMAIL:
        from apps.notifications.tasks import send_email

        to = challenge.destination
        subject, body = _email_content(challenge, code)
        prefix = "pwreset" if challenge.purpose == VerificationPurpose.PASSWORD_RESET else "otp"
        key = f"{prefix}-{challenge_id}-{challenge.resend_count}"
        transaction.on_commit(
            lambda: send_email.delay(to, subject, body, idempotency_key=key), robust=True,
        )
        return

    from apps.messaging.tasks import send_verification_message

    transaction.on_commit(
        lambda: send_verification_message.delay(challenge_id, code), robust=True,
    )
