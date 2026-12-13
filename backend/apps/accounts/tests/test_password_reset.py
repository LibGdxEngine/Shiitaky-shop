import uuid
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserStatus, VerificationChallenge, VerificationChannel
from apps.accounts.tests.utils import SEND_EMAIL, ClearCacheMixin, emailed_code


class PasswordResetTests(ClearCacheMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.shopper = User.objects.create_customer_user("shopper@example.com", "Password123")
        self.owner = User.objects.create_user(
            email="owner@example.com", phone="+201011112222", password="Password123!",
            status=UserStatus.ACTIVE, phone_verified_at=timezone.now(),
        )

    def forgot(self, identifier):
        with patch(SEND_EMAIL) as email, self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("auth:password_forgot"), {"identifier": identifier}, format="json")
        return response, email

    def verify(self, challenge_id, code):
        return self.client.post(
            reverse("auth:password_reset_verify"), {"challenge_id": challenge_id, "code": code}, format="json",
        )

    def test_existing_and_unknown_identifiers_get_the_same_shape(self):
        known, _ = self.forgot("shopper@example.com")
        unknown, email = self.forgot("nobody@example.com")
        self.assertEqual(known.status_code, unknown.status_code)
        self.assertEqual(known.status_code, status.HTTP_200_OK)
        self.assertEqual(set(known.data), set(unknown.data))
        self.assertEqual(set(known.data), {"message", "challenge_id"})
        self.assertEqual(known.data["message"], unknown.data["message"])
        uuid.UUID(unknown.data["challenge_id"])
        self.assertFalse(VerificationChallenge.objects.filter(pk=unknown.data["challenge_id"]).exists())
        email.assert_not_called()

    def test_shopper_without_phone_gets_an_email(self):
        response, email = self.forgot("shopper@example.com")
        email.assert_called_once()
        self.assertEqual(email.call_args.args[0], "shopper@example.com")
        self.assertTrue(email.call_args.kwargs["idempotency_key"].startswith("pwreset-"))
        challenge = VerificationChallenge.objects.get(pk=response.data["challenge_id"])
        self.assertEqual(challenge.channel, VerificationChannel.EMAIL)

    def test_verified_phone_owner_still_gets_an_email(self):
        response, email = self.forgot("owner@example.com")
        email.assert_called_once()
        self.assertEqual(email.call_args.args[0], "owner@example.com")
        challenge = VerificationChallenge.objects.get(pk=response.data["challenge_id"])
        self.assertEqual(challenge.channel, VerificationChannel.EMAIL)

    def test_decoy_challenge_id_fails_verification_generically(self):
        decoy = self.forgot("nobody@example.com")[0].data["challenge_id"]
        response = self.verify(decoy, "123456")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["error"]["fields"]["non_field_errors"], ["الكود غير صحيح أو انتهت صلاحيته"],
        )

    def test_email_reset_marks_the_email_verified_and_resets(self):
        # (e)
        response, email = self.forgot("shopper@example.com")
        verified = self.verify(response.data["challenge_id"], emailed_code(email))
        self.assertEqual(verified.status_code, status.HTTP_200_OK, verified.content)
        self.shopper.refresh_from_db()
        self.assertIsNotNone(self.shopper.email_verified_at)

        reset = self.client.post(reverse("auth:password_reset_confirm"), {
            "reset_token": verified.data["reset_token"], "new_password": "BrandNew123",
        }, format="json")
        self.assertEqual(reset.status_code, status.HTTP_200_OK)
        self.shopper.refresh_from_db()
        self.assertTrue(self.shopper.check_password("BrandNew123"))

    def test_blocked_user_gets_the_generic_response_and_nothing_is_sent(self):
        User.objects.filter(pk=self.shopper.pk).update(status=UserStatus.BLOCKED)
        response, email = self.forgot("shopper@example.com")
        self.assertEqual(set(response.data), {"message", "challenge_id"})
        email.assert_not_called()
        self.assertFalse(VerificationChallenge.objects.exists())

    def test_forgot_is_throttled(self):
        for _ in range(5):
            self.assertEqual(self.forgot("nobody@example.com")[0].status_code, status.HTTP_200_OK)
        self.assertEqual(self.forgot("nobody@example.com")[0].status_code, status.HTTP_429_TOO_MANY_REQUESTS)
