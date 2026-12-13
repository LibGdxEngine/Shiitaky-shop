from core.api_errors import validation_error_response
from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers import (
    UserProfileSerializer,
    EmailChangeSerializer,
)
from apps.accounts.services import (
    update_profile,
    change_email,
)


class UserProfileView(APIView):
    """
    Retrieve or update the authenticated user profile.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        user = update_profile(
            request.user,
            first_name=serializer.validated_data.get("first_name"),
            last_name=serializer.validated_data.get("last_name"),
            bio=serializer.validated_data.get("bio"),
            avatar_url=serializer.validated_data.get("avatar_url"),
        )
        return Response(UserProfileSerializer(user).data, status=status.HTTP_200_OK)


class EmailChangeView(APIView):
    """
    Update email address requiring password verification.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = EmailChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            change_email(
                user=request.user,
                new_email=serializer.validated_data["new_email"],
                password=serializer.validated_data["password"],
            )
            return Response(
                {"message": "Email address updated successfully."},
                status=status.HTTP_200_OK,
            )
        except ValidationError as exc:
            return validation_error_response(exc)
