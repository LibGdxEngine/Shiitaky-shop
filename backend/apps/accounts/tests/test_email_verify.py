from unittest.mock import patch

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import (
    SocialAccount,
    User,
    UserStatus,
    VerificationChallenge,
    VerificationChannel,
    VerificationPurpose,
)
from apps.accounts.services.authentication import issue_tokens_for_user
from apps.accounts.tests.utils import (
    GOOGLE_ENABLED,
    SEND_EMAIL,
    VERIFY_TARGET,
    ClearCacheMixin,
    age,
    emailed_code,
    google_claims,
)

REQUEST = "auth:email_verify_request"
CONFIRM = "auth:email_verify_confirm"


class EmailVerifyTests(ClearCacheMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.user = age(User.objects.create_customer_user("social@example.com", "Password123"))
        self.authenticate(self.user)

    def authenticate(self, user):
        tokens = issue_tokens_for_user(user, allow_phone_onboarding=True)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')

    def request_code(self):
        with patch(SEND_EMAIL) as send, self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse(REQUEST))
        return response, send

    def confirm(self, code):
        return self.client.post(reverse(CONFIRM), {"code": code}, format="json")

    def test_shopper_token_requests_and_confirms(self):
        response, send = self.request_code()
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data, {"expires_in": 600})
        self.assertNotIn("challenge_id", response.data)
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0], "social@example.com")
        challenge = VerificationChallenge.objects.get(user=self.user)
        self.assertEqual(challenge.purpose, VerificationPurpose.VERIFY_EMAIL)
        self.assertEqual(challenge.channel, VerificationChannel.EMAIL)

        response = self.confirm(emailed_code(send))
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.email_verified_at)

    def test_full_scope_user_can_verify_too(self):
        dashboard = age(User.objects.create_user(
            email="owner@example.com", phone="+201011112222", password="Password123!",
            status=UserStatus.ACTIVE, phone_verified_at=timezone.now(),
        ))
        self.authenticate(dashboard)
        response, send = self.request_code()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.confirm(emailed_code(send)).status_code, status.HTTP_200_OK)

    def test_wrong_code_is_generic_and_leaves_email_unverified(self):
        self.request_code()
        response = self.confirm("000000")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["error"]["fields"]["non_field_errors"], ["الكود غير صحيح أو انتهت صلاحيته"])
        self.user.refresh_from_db()
        self.assertIsNone(self.user.email_verified_at)

    def test_confirm_without_any_challenge_gets_the_same_error(self):
        self.request_code()
        wrong = self.confirm("000000")
        VerificationChallenge.objects.all().delete()
        missing = self.confirm("000000")
        self.assertEqual((wrong.status_code, wrong.content), (missing.status_code, missing.content))

    def test_anonymous_is_rejected(self):
        self.client.credentials()
        self.assertEqual(self.client.post(reverse(REQUEST)).status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(SOCIAL_AUTH_PROVIDERS=GOOGLE_ENABLED)
    def test_google_links_after_email_is_verified(self):
        # (d) Refused before, linked after the email code proves ownership.
        def google():
            with patch(VERIFY_TARGET, return_value=google_claims()):
                return APIClient().post(
                    reverse("auth:social_auth", kwargs={"provider": "google"}), {"token": "t"}, format="json",
                )

        self.assertEqual(google().status_code, status.HTTP_409_CONFLICT)
        _, send = self.request_code()
        self.assertEqual(self.confirm(emailed_code(send)).status_code, status.HTTP_200_OK)

        response = google()
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["user"]["id"], str(self.user.id))
        self.assertEqual(SocialAccount.objects.filter(user=self.user).count(), 1)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Password123"))

    def test_fourth_request_in_an_hour_is_throttled(self):
        for _ in range(3):
            self.assertEqual(self.request_code()[0].status_code, status.HTTP_200_OK)
        self.assertEqual(self.request_code()[0].status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_new_request_invalidates_the_old_code(self):
        _, first = self.request_code()
        old_code = emailed_code(first)
        _, second = self.request_code()
        new_code = emailed_code(second)
        self.assertEqual(
            VerificationChallenge.objects.filter(user=self.user, consumed_at__isnull=True).count(), 1,
        )
        if old_code != new_code:
            self.assertEqual(self.confirm(old_code).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.confirm(new_code).status_code, status.HTTP_200_OK)

    def test_confirm_cap_refuses_even_a_fresh_challenge(self):
        self.request_code()
        for _ in range(10):
            self.assertEqual(self.confirm("000000").status_code, status.HTTP_400_BAD_REQUEST)
        _, send = self.request_code()
        response = self.confirm(emailed_code(send))
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.email_verified_at)

    def test_account_younger_than_two_minutes_is_refused(self):
        young = User.objects.create_customer_user("young@example.com", "Password123")
        self.authenticate(young)
        response, send = self.request_code()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        send.assert_not_called()
        self.assertFalse(VerificationChallenge.objects.filter(user=young).exists())
