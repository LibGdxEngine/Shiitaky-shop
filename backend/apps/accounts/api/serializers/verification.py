from rest_framework import serializers


class EmailVerifyConfirmSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=10)


class PasswordResetResendSerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField()
