from core.api_errors import validation_error_response
from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers import EmailVerifyConfirmSerializer
from apps.accounts.services.email_verification import (
    confirm_email_verification,
    request_email_verification,
)
from apps.accounts.throttles import (
    EmailVerifyConfirmThrottle,
    EmailVerifyRequestDailyThrottle,
    EmailVerifyRequestThrottle,
)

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
