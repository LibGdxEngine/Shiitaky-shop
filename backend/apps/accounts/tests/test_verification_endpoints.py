"""
The public endpoints that take a challenge_id must not tell a decoy from a real PASSWORD_RESET id,
must not burn its attempts, and must resend on the challenge's own channel.
"""
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import (
    User,
    UserStatus,
    VerificationChallenge,
    VerificationChannel,
    VerificationPurpose,
)
from apps.accounts.services.verification import compute_code_digest, create_verification_challenge
from apps.accounts.tests.utils import SEND_EMAIL, SEND_WHATSAPP, ClearCacheMixin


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
        with patch(SEND_EMAIL) as email, patch(SEND_WHATSAPP) as whatsapp, \
                self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse(name), body, format="json")
        return response, email, whatsapp

    def make_challenge(self, user, purpose, *, sent_ago=timedelta(minutes=2)):
        challenge, _ = create_verification_challenge(
            user=user, purpose=purpose, destination=user.phone or user.email,
        )
        VerificationChallenge.objects.filter(pk=challenge.pk).update(last_sent_at=timezone.now() - sent_ago)
        return challenge

    def test_decoy_and_real_reset_ids_are_byte_identical_on_every_endpoint(self):
        cases = {
            "auth:verification_confirm": {"code": "000000"},
            "auth:verification_resend": {},
            "auth:password_reset_verify": {"code": "000000"},
            "auth:password_reset_resend": {},
        }
        for name, extra in cases.items():
            with self.subTest(endpoint=name):
                real, _, _ = self.post(name, {"challenge_id": str(self.reset.pk), **extra})
                decoy, _, _ = self.post(name, {"challenge_id": self.decoy, **extra})
                self.assertEqual(real.status_code, decoy.status_code)
                self.assertEqual(real.content, decoy.content)

    def test_reset_resend_parity_covers_cooldown_and_limit(self):
        # A8: a real id inside its cooldown, or past its resend limit, looks like a decoy.
        decoy, _, _ = self.post("auth:password_reset_resend", {"challenge_id": self.decoy})
        cooling, email, _ = self.post("auth:password_reset_resend", {"challenge_id": str(self.reset.pk)})
        email.assert_not_called()
        VerificationChallenge.objects.filter(pk=self.reset.pk).update(
            resend_count=5, last_sent_at=timezone.now() - timedelta(minutes=5),
        )
        limited, email, _ = self.post("auth:password_reset_resend", {"challenge_id": str(self.reset.pk)})
        email.assert_not_called()
        for response in (cooling, limited):
            self.assertEqual((response.status_code, response.content), (decoy.status_code, decoy.content))
        self.assertEqual(decoy.status_code, status.HTTP_200_OK)

    def test_reset_id_on_generic_confirm_does_not_consume_an_attempt(self):
        response, _, _ = self.post("auth:verification_confirm", {"challenge_id": str(self.reset.pk), "code": "123456"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.reset.refresh_from_db()
        self.assertEqual(self.reset.attempt_count, 0)
        self.assertIsNone(self.reset.consumed_at)

    def test_email_reset_challenge_is_resent_by_email(self):
        VerificationChallenge.objects.filter(pk=self.reset.pk).update(last_sent_at=timezone.now() - timedelta(minutes=2))
        response, email, whatsapp = self.post("auth:password_reset_resend", {"challenge_id": str(self.reset.pk)})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        email.assert_called_once()
        whatsapp.assert_not_called()
        self.assertEqual(email.call_args.args[0], "shopper@example.com")
        self.reset.refresh_from_db()
        self.assertEqual(self.reset.resend_count, 1)

    def test_verify_email_challenge_is_not_resendable_by_id(self):
        challenge = self.make_challenge(self.shopper, VerificationPurpose.VERIFY_EMAIL)
        response, email, whatsapp = self.post("auth:verification_resend", {"challenge_id": str(challenge.pk)})
        decoy, _, _ = self.post("auth:verification_resend", {"challenge_id": self.decoy})
        self.assertEqual((response.status_code, response.content), (decoy.status_code, decoy.content))
        email.assert_not_called()
        whatsapp.assert_not_called()

    def test_change_phone_cannot_be_confirmed_through_the_generic_endpoint(self):
        owner = User.objects.create_user(
            email="owner@example.com", phone="+201011112222", password="Password123!",
            status=UserStatus.ACTIVE, phone_verified_at=timezone.now(),
        )
        challenge = self.make_challenge(owner, VerificationPurpose.CHANGE_PHONE)
        challenge.code_digest = compute_code_digest("123456")
        challenge.save(update_fields=["code_digest"])
        response, _, _ = self.post("auth:verification_confirm", {"challenge_id": str(challenge.pk), "code": "123456"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        challenge.refresh_from_db()
        self.assertIsNone(challenge.consumed_at)

    def test_signup_and_change_phone_resends_keep_their_message(self):
        pending = User.objects.create_user(email="new@example.com", phone="+201033334444", password="Password123!")
        for purpose in (VerificationPurpose.SIGNUP, VerificationPurpose.CHANGE_PHONE):
            with self.subTest(purpose=purpose):
                challenge = self.make_challenge(pending, purpose)
                response, email, whatsapp = self.post("auth:verification_resend", {"challenge_id": str(challenge.pk)})
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["message"], "Verification code resent successfully.")
                whatsapp.assert_called_once()
                email.assert_not_called()

    def test_delete_account_resend_only_for_its_authenticated_owner(self):
        owner = User.objects.create_user(
            email="owner@example.com", phone="+201011112222", password="Password123!",
            status=UserStatus.ACTIVE, phone_verified_at=timezone.now(),
        )
        challenge = self.make_challenge(owner, VerificationPurpose.DELETE_ACCOUNT)
        body = {"challenge_id": str(challenge.pk)}

        anonymous, _, _ = self.post("auth:verification_resend", body)
        self.assertEqual(anonymous.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(self.shopper)
        stranger, _, _ = self.post("auth:verification_resend", body)
        self.assertEqual(stranger.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(owner)
        mine, _, whatsapp = self.post("auth:verification_resend", body)
        self.assertEqual(mine.status_code, status.HTTP_200_OK)
        whatsapp.assert_called_once()
        self.assertEqual(challenge.channel, VerificationChannel.WHATSAPP)
