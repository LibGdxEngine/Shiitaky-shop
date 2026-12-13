"""
The public endpoints that take a challenge_id must not tell a decoy from a real PASSWORD_RESET id,
must not burn its attempts, and must resend by email.
"""
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User, VerificationChallenge, VerificationChannel, VerificationPurpose
from apps.accounts.services.delivery import deliver_challenge
from apps.accounts.services.verification import compute_code_digest, create_verification_challenge
from apps.accounts.tests.utils import SEND_EMAIL, ClearCacheMixin


class ChallengeEndpointTests(ClearCacheMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.shopper = User.objects.create_customer_user("shopper@example.com", "Password123")
        with patch(SEND_EMAIL):
            response = self.client.post(
                reverse("auth:password_forgot"), {"identifier": "shopper@example.com"}, format="json",
            )
        self.reset = VerificationChallenge.objects.get(pk=response.data["challenge_id"])
        self.reset.code_digest = compute_code_digest("123456")
        self.reset.save(update_fields=["code_digest"])
        self.decoy = str(uuid.uuid4())

    def post(self, name, body):
        with patch(SEND_EMAIL) as email, self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse(name), body, format="json")
        return response, email

    def test_decoy_and_real_reset_ids_are_byte_identical_on_every_endpoint(self):
        cases = {
            "auth:password_reset_verify": {"code": "000000"},
            "auth:password_reset_resend": {},
        }
        for name, extra in cases.items():
            with self.subTest(endpoint=name):
                real, _ = self.post(name, {"challenge_id": str(self.reset.pk), **extra})
                decoy, _ = self.post(name, {"challenge_id": self.decoy, **extra})
                self.assertEqual(real.status_code, decoy.status_code)
                self.assertEqual(real.content, decoy.content)

    def test_reset_resend_parity_covers_cooldown_and_limit(self):
        # A8: a real id inside its cooldown, or past its resend limit, looks like a decoy.
        decoy, _ = self.post("auth:password_reset_resend", {"challenge_id": self.decoy})
        cooling, email = self.post("auth:password_reset_resend", {"challenge_id": str(self.reset.pk)})
        email.assert_not_called()
        VerificationChallenge.objects.filter(pk=self.reset.pk).update(
            resend_count=5, last_sent_at=timezone.now() - timedelta(minutes=5),
        )
        limited, email = self.post("auth:password_reset_resend", {"challenge_id": str(self.reset.pk)})
        email.assert_not_called()
        for response in (cooling, limited):
            self.assertEqual((response.status_code, response.content), (decoy.status_code, decoy.content))
        self.assertEqual(decoy.status_code, status.HTTP_200_OK)

    def test_email_reset_challenge_is_resent_by_email(self):
        VerificationChallenge.objects.filter(pk=self.reset.pk).update(last_sent_at=timezone.now() - timedelta(minutes=2))
        response, email = self.post("auth:password_reset_resend", {"challenge_id": str(self.reset.pk)})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        email.assert_called_once()
        self.assertEqual(email.call_args.args[0], "shopper@example.com")
        self.reset.refresh_from_db()
        self.assertEqual(self.reset.resend_count, 1)


class DeliveryTests(APITestCase):
    def test_legacy_whatsapp_challenge_is_never_sent(self):
        user = User.objects.create_customer_user("legacy@example.com", "Password123")
        challenge, code = create_verification_challenge(
            user=user, purpose=VerificationPurpose.PASSWORD_RESET,
            destination="+201011112222", channel=VerificationChannel.WHATSAPP,
        )
        with patch(SEND_EMAIL) as email, self.captureOnCommitCallbacks(execute=True), \
                self.assertLogs("apps.accounts.services.delivery", "WARNING"):
            deliver_challenge(challenge, code)
        email.assert_not_called()
