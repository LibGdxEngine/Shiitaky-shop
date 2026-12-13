from rest_framework import serializers
from apps.accounts.models import User


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "phone",
            "first_name",
            "last_name",
            "avatar_url",
            "bio",
            "status",
            "phone_verified_at",
            "email_verified_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "email",
            "phone",
            "status",
            "phone_verified_at",
            "email_verified_at",
            "created_at",
            "updated_at",
        ]


class EmailChangeSerializer(serializers.Serializer):
    new_email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
