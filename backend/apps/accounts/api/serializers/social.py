from rest_framework import serializers


class SocialAuthSerializer(serializers.Serializer):
    token = serializers.CharField(write_only=True, trim_whitespace=True)


class SocialLinkRequestSerializer(serializers.Serializer):
    ticket = serializers.CharField(write_only=True, trim_whitespace=True)


class SocialLinkConfirmSerializer(serializers.Serializer):
    ticket = serializers.CharField(write_only=True, trim_whitespace=True)
    code = serializers.CharField(max_length=10, write_only=True)
    mode = serializers.ChoiceField(
        choices=[("link", "This is my account"), ("reclaim", "I did not create this account")],
        help_text='"link" keeps the account as it is; "reclaim" wipes its password, sessions, unverified '
                  'phone and store contact data before linking.',
    )
