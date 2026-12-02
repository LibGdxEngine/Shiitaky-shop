from core.api_errors import error_response
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api_errors import validation_error_response
from django.core.exceptions import ValidationError

from apps.accounts.api.serializers import (
    SocialAuthSerializer,
    SocialLinkConfirmSerializer,
    SocialLinkRequestSerializer,
)
from apps.accounts.services import (
    authenticate_with_social_provider,
    get_enabled_providers,
    ProviderNotConfiguredError,
    SocialAuthError,
    SocialLinkRequiresPasswordError,
)
from apps.accounts.services.social.link import confirm_link, request_link_code
from apps.accounts.throttles import LinkConfirmThrottle, LinkRequestDailyThrottle, LinkRequestThrottle

LINK_REQUIRES_PASSWORD_MESSAGE = (
    "الإيميل ده مسجل عندنا بباسورد. ادخل بالباسورد أو استرجعه بالإيميل، وبعدها تقدر تربط جوجل"
)


class SocialProvidersView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"providers": get_enabled_providers()}, status=status.HTTP_200_OK)


class SocialAuthView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, provider):
        serializer = SocialAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            tokens = authenticate_with_social_provider(
                provider=provider,
                token=serializer.validated_data["token"],
            )
            return Response(tokens, status=status.HTTP_200_OK)
        except SocialLinkRequiresPasswordError as exc:
            return error_response(
                "link_requires_password", LINK_REQUIRES_PASSWORD_MESSAGE,
                context={"ticket": exc.ticket},
                status=status.HTTP_409_CONFLICT,
            )
        except ProviderNotConfiguredError as exc:
            return error_response(
                "PROVIDER_NOT_CONFIGURED", str(exc),
                status=status.HTTP_400_BAD_REQUEST,
            )
        except SocialAuthError as exc:
            return error_response(
                "SOCIAL_AUTH_FAILED", str(exc),
                status=status.HTTP_401_UNAUTHORIZED,
            )


class SocialLinkRequestView(APIView):
    """
    Emails a code to the address in a link ticket (from a 409 link_requires_password).
    Always the same 200 response.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LinkRequestThrottle, LinkRequestDailyThrottle]

    def post(self, request):
        serializer = SocialLinkRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(request_link_code(serializer.validated_data["ticket"]), status=status.HTTP_200_OK)


class SocialLinkConfirmView(APIView):
    """
    Confirms the emailed code and links Google ("link") or takes the account back ("reclaim").
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LinkConfirmThrottle]

    def post(self, request):
        serializer = SocialLinkConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            confirm_link(data["ticket"], data["code"], data["mode"])
        except ValidationError as exc:
            return validation_error_response(exc)
        return Response({"message": "تم ربط حساب جوجل. سجّل الدخول بجوجل تاني."}, status=status.HTTP_200_OK)
