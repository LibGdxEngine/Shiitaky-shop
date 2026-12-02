from core.api_errors import validation_error_response
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers import (
    EmailVerifyConfirmSerializer,
    VerificationConfirmSerializer,
    VerificationResendSerializer,
)
from apps.accounts.models import UserStatus, VerificationPurpose
from apps.accounts.selectors import get_challenge_by_id
from apps.accounts.services import (
    verify_challenge_code,
    resend_verification_challenge,
    issue_tokens_for_user,
)
from apps.accounts.services.delivery import deliver_challenge
from apps.accounts.services.email_verification import (
    confirm_email_verification,
    request_email_verification,
)
from apps.accounts.throttles import (
    EmailVerifyConfirmThrottle,
    EmailVerifyRequestDailyThrottle,
    EmailVerifyRequestThrottle,
)

# The exact error an unknown challenge id gets. Purposes these endpoints do not serve get it
# too, so a PASSWORD_RESET or VERIFY_EMAIL id cannot be probed or have its attempts burned here.
NOT_FOUND = "Verification challenge not found."
CONFIRMABLE_PURPOSES = {VerificationPurpose.SIGNUP}
RESENDABLE_PURPOSES = {VerificationPurpose.SIGNUP, VerificationPurpose.CHANGE_PHONE}


def _challenge_for(challenge_id, purposes, request=None):
    challenge = get_challenge_by_id(challenge_id)
    if challenge is None:
        raise ValidationError(NOT_FOUND)
    if challenge.purpose in purposes:
        return challenge
    # Account deletion codes may be resent by their authenticated owner only.
    if (
        request is not None
        and challenge.purpose == VerificationPurpose.DELETE_ACCOUNT
        and request.user.is_authenticated
        and challenge.user_id == request.user.pk
    ):
        return challenge
    raise ValidationError(NOT_FOUND)


class VerificationConfirmView(APIView):
    """
    Confirms a SIGNUP OTP challenge: marks the user ACTIVE, sets phone_verified_at, and issues
    JWT tokens directly. Other purposes have their own confirm endpoints.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerificationConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        challenge_id = str(serializer.validated_data["challenge_id"])
        code = serializer.validated_data["code"]

        try:
            _challenge_for(challenge_id, CONFIRMABLE_PURPOSES)
            challenge = verify_challenge_code(
                challenge_id=challenge_id, code=code, expected_purpose=VerificationPurpose.SIGNUP,
            )
            user = challenge.user

            user.phone_verified_at = timezone.now()
            user.status = UserStatus.ACTIVE
            user.save(update_fields=["phone_verified_at", "status", "updated_at"])

            # Issue JWT tokens immediately so the user doesn't have to log in again
            token_data = issue_tokens_for_user(user)
            return Response(
                {
                    "message": "Phone verified successfully. Welcome!",
                    **token_data,
                },
                status=status.HTTP_200_OK,
            )
        except ValidationError as exc:
            return validation_error_response(exc)


class VerificationResendView(APIView):
    """
    Resends a SIGNUP or CHANGE_PHONE code (or DELETE_ACCOUNT for its authenticated owner) on the
    challenge's own channel, respecting cooldown and maximum resend limits.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerificationResendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        challenge_id = str(serializer.validated_data["challenge_id"])

        try:
            _challenge_for(challenge_id, RESENDABLE_PURPOSES, request)
            challenge, new_code = resend_verification_challenge(challenge_id=challenge_id)
            deliver_challenge(challenge, new_code)

            return Response(
                {
                    "message": "Verification code resent successfully.",
                    "expires_in": 300,
                },
                status=status.HTTP_200_OK,
            )
        except ValidationError as exc:
            return validation_error_response(exc)


class EmailVerifyRequestView(APIView):
    """
    Emails a code that proves the signed-in user owns their email. One live code per user.
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [EmailVerifyRequestThrottle, EmailVerifyRequestDailyThrottle]

    def post(self, request):
        try:
            return Response(request_email_verification(request.user), status=status.HTTP_200_OK)
        except ValidationError as exc:
            return validation_error_response(exc)


class EmailVerifyConfirmView(APIView):
    """
    Confirms the emailed code and marks the email verified. The cap is per user, not per code.
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [EmailVerifyConfirmThrottle]

    def post(self, request):
        serializer = EmailVerifyConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            confirm_email_verification(request.user, serializer.validated_data["code"])
        except ValidationError as exc:
            return validation_error_response(exc)
        return Response({"message": "تم تأكيد الإيميل."}, status=status.HTTP_200_OK)
