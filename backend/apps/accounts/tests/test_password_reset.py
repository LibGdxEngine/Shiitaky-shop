import uuid
from unittest.mock import patch

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserStatus, VerificationChallenge, VerificationChannel
from apps.accounts.services.verification import compute_code_digest
from apps.accounts.tests.utils import SEND_EMAIL, SEND_WHATSAPP, ClearCacheMixin, emailed_code


class PasswordResetTests(ClearCacheMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.shopper = User.objects.create_customer_user("shopper@example.com", "Password123")
        self.owner = User.objects.create_user(
            email="owner@example.com", phone="+201011112222", password="Password123!",
            status=UserStatus.ACTIVE, phone_verified_at=timezone.now(),
        )

    def forgot(self, identifier):
        with patch(SEND_EMAIL) as email, patch(SEND_WHATSAPP) as whatsapp, \
                self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("auth:password_forgot"), {"identifier": identifier}, format="json")
        return response, email, whatsapp

    def verify(self, challenge_id, code):
        return self.client.post(
            reverse("auth:password_reset_verify"), {"challenge_id": challenge_id, "code": code}, format="json",
        )

    def test_existing_and_unknown_identifiers_get_the_same_shape(self):
        known, _, _ = self.forgot("shopper@example.com")
        unknown, email, whatsapp = self.forgot("nobody@example.com")
        self.assertEqual(known.status_code, unknown.status_code)
        self.assertEqual(known.status_code, status.HTTP_200_OK)
        self.assertEqual(set(known.data), set(unknown.data))
        self.assertEqual(set(known.data), {"message", "challenge_id"})
        self.assertEqual(known.data["message"], unknown.data["message"])
        uuid.UUID(unknown.data["challenge_id"])
        self.assertFalse(VerificationChallenge.objects.filter(pk=unknown.data["challenge_id"]).exists())
        email.assert_not_called()
        whatsapp.assert_not_called()

    def test_shopper_without_phone_gets_an_email(self):
        response, email, whatsapp = self.forgot("shopper@example.com")
        email.assert_called_once()
        whatsapp.assert_not_called()
        self.assertEqual(email.call_args.args[0], "shopper@example.com")
        self.assertTrue(email.call_args.kwargs["idempotency_key"].startswith("pwreset-"))
        challenge = VerificationChallenge.objects.get(pk=response.data["challenge_id"])
        self.assertEqual(challenge.channel, VerificationChannel.EMAIL)

    @override_settings(WHATSAPP_PROVIDER_CONFIGURED=True)
    def test_verified_phone_gets_whatsapp_when_the_provider_is_configured(self):
        _, email, whatsapp = self.forgot("owner@example.com")
        whatsapp.assert_called_once()
        email.assert_not_called()

    @override_settings(WHATSAPP_PROVIDER_CONFIGURED=False)
    def test_verified_phone_gets_email_when_the_provider_is_not_configured(self):
        _, email, whatsapp = self.forgot("owner@example.com")
        email.assert_called_once()
        whatsapp.assert_not_called()

    def test_decoy_challenge_id_fails_verification_generically(self):
        decoy = self.forgot("nobody@example.com")[0].data["challenge_id"]
        response = self.verify(decoy, "123456")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["error"]["fields"]["non_field_errors"], ["الكود غير صحيح أو انتهت صلاحيته"],
        )

    def test_email_reset_marks_the_email_verified_and_resets(self):
        # (e)
        response, email, _ = self.forgot("shopper@example.com")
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

    @override_settings(WHATSAPP_PROVIDER_CONFIGURED=True)
    def test_whatsapp_reset_does_not_mark_the_email_verified(self):
        response, _, _ = self.forgot("owner@example.com")
        challenge = VerificationChallenge.objects.get(pk=response.data["challenge_id"])
        challenge.code_digest = compute_code_digest("123456")
        challenge.save(update_fields=["code_digest"])
        self.assertEqual(self.verify(str(challenge.pk), "123456").status_code, status.HTTP_200_OK)
        self.owner.refresh_from_db()
        self.assertIsNone(self.owner.email_verified_at)

    def test_blocked_user_gets_the_generic_response_and_nothing_is_sent(self):
        User.objects.filter(pk=self.shopper.pk).update(status=UserStatus.BLOCKED)
        response, email, whatsapp = self.forgot("shopper@example.com")
        self.assertEqual(set(response.data), {"message", "challenge_id"})
        email.assert_not_called()
        whatsapp.assert_not_called()
        self.assertFalse(VerificationChallenge.objects.exists())

    def test_forgot_is_throttled(self):
        for _ in range(5):
            self.assertEqual(self.forgot("nobody@example.com")[0].status_code, status.HTTP_200_OK)
        self.assertEqual(self.forgot("nobody@example.com")[0].status_code, status.HTTP_429_TOO_MANY_REQUESTS)
