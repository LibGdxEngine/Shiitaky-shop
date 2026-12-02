import time
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import SocialAccount, User, UserStatus
from apps.accounts.services.authentication import issue_tokens_for_user
from apps.accounts.services.email_verification import issue_email_challenge
from apps.accounts.services.social import SocialIdentity
from apps.accounts.services.social.link import confirm_link, make_link_ticket
from apps.accounts.services.verification import compute_code_digest
from apps.accounts.signals import account_reclaimed
from apps.accounts.tests.utils import (
    GOOGLE_ENABLED,
    SEND_EMAIL,
    VERIFY_TARGET,
    ClearCacheMixin,
    emailed_code,
    google_claims,
)

GENERIC_ERROR = ["الكود غير صحيح أو انتهت صلاحيته"]


@override_settings(SOCIAL_AUTH_PROVIDERS=GOOGLE_ENABLED)
class SocialLinkTests(ClearCacheMixin, APITestCase):
    def setUp(self):
        super().setUp()
        # Registered with the victim's email by someone else: unverified email and phone.
        self.user = User.objects.create_user(
            email="social@example.com", phone="01039811349", password="Squatter123",
            status=UserStatus.ACTIVE,
        )

    def google(self):
        with patch(VERIFY_TARGET, return_value=google_claims()):
            return APIClient().post(
                reverse("auth:social_auth", kwargs={"provider": "google"}), {"token": "t"}, format="json",
            )

    def ticket(self):
        response = self.google()
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        return response.data["error"]["context"]["ticket"]

    def request_code(self, ticket):
        with patch(SEND_EMAIL) as send, self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("auth:social_link_request"), {"ticket": ticket}, format="json")
        return response, send

    def confirm(self, ticket, code, mode="link"):
        return self.client.post(
            reverse("auth:social_link_confirm"), {"ticket": ticket, "code": code, "mode": mode}, format="json",
        )

    def test_link_mode_verifies_email_keeps_password_and_links(self):
        ticket = self.ticket()
        response, send = self.request_code(ticket)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(send.call_args.args[0], "social@example.com")

        response = self.confirm(ticket, emailed_code(send))
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.email_verified_at)
        self.assertTrue(self.user.check_password("Squatter123"))
        self.assertEqual(self.user.phone, "+201039811349")
        self.assertTrue(SocialAccount.objects.filter(user=self.user, provider_user_id="google-sub-123").exists())

        again = self.google()
        self.assertEqual(again.status_code, status.HTTP_200_OK)
        self.assertEqual(again.data["user"]["id"], str(self.user.id))

    def test_reclaim_wipes_password_sessions_and_unverified_phone(self):
        old_access = issue_tokens_for_user(self.user, allow_phone_onboarding=True)["access"]
        version = self.user.token_version
        ticket = self.ticket()
        _, send = self.request_code(ticket)

        response = self.confirm(ticket, emailed_code(send), mode="reclaim")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.user.refresh_from_db()
        self.assertFalse(self.user.has_usable_password())
        self.assertEqual(self.user.token_version, version + 1)
        self.assertIsNone(self.user.phone)
        self.assertIsNotNone(self.user.email_verified_at)
        self.assertEqual(SocialAccount.objects.filter(user=self.user).count(), 1)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(self.client.get(reverse("auth:me")).status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.credentials()
        self.assertEqual(self.google().status_code, status.HTTP_200_OK)

    def test_reclaim_keeps_a_verified_phone(self):
        User.objects.filter(pk=self.user.pk).update(phone_verified_at=timezone.now())
        ticket = self.ticket()
        _, send = self.request_code(ticket)
        self.assertEqual(self.confirm(ticket, emailed_code(send), mode="reclaim").status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone, "+201039811349")

    def test_wrong_code_tampered_and_expired_tickets_fail_identically(self):
        ticket = self.ticket()
        _, send = self.request_code(ticket)
        wrong = self.confirm(ticket, "000000" if emailed_code(send) != "000000" else "111111")
        tampered = self.confirm(ticket[:-2] + ("aa" if not ticket.endswith("aa") else "bb"), emailed_code(send))
        with patch("django.core.signing.time.time", return_value=time.time() + 16 * 60):
            expired = self.confirm(ticket, emailed_code(send))
        for response in (wrong, tampered, expired):
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(response.content, wrong.content)
        self.assertEqual(response.data["error"]["fields"]["non_field_errors"], GENERIC_ERROR)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.email_verified_at)
        self.assertFalse(SocialAccount.objects.exists())

    def test_tampered_ticket_request_is_generic_and_sends_nothing(self):
        real, _ = self.request_code(self.ticket())
        fake, send = self.request_code("not-a-ticket")
        self.assertEqual((fake.status_code, fake.content), (real.status_code, real.content))
        send.assert_not_called()

    def test_link_request_is_throttled_per_ticket_user(self):
        ticket = self.ticket()
        for _ in range(3):
            self.assertEqual(self.request_code(ticket)[0].status_code, status.HTTP_200_OK)
        self.assertEqual(self.request_code(self.ticket())[0].status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_link_confirm_is_throttled_per_ticket_user(self):
        ticket = self.ticket()
        self.request_code(ticket)
        for _ in range(10):
            self.confirm(ticket, "000000")
        _, send = self.request_code(ticket)
        response = self.confirm(ticket, emailed_code(send))
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertFalse(SocialAccount.objects.exists())

    def test_blocked_user_ticket_is_refused(self):
        ticket = self.ticket()
        User.objects.filter(pk=self.user.pk).update(status=UserStatus.BLOCKED)
        _, send = self.request_code(ticket)
        send.assert_not_called()


class ReclaimFailsClosedTests(TestCase):
    def test_a_failing_receiver_rolls_the_reclaim_back(self):
        user = User.objects.create_user(
            email="social@example.com", phone="01039811349", password="Squatter123", status=UserStatus.ACTIVE,
        )
        identity = SocialIdentity(provider="google", provider_user_id="sub-1", email="social@example.com")
        ticket = make_link_ticket(user, identity)
        with patch(SEND_EMAIL):
            challenge = issue_email_challenge(user)
        challenge.code_digest = compute_code_digest("123456")
        challenge.save(update_fields=["code_digest"])

        def explode(sender, user, **kwargs):
            raise RuntimeError("receiver failed")

        account_reclaimed.connect(explode, dispatch_uid="test_explode")
        self.addCleanup(account_reclaimed.disconnect, dispatch_uid="test_explode")
        with self.assertRaises(RuntimeError):
            confirm_link(ticket, "123456", "reclaim")

        user.refresh_from_db()
        self.assertTrue(user.check_password("Squatter123"))
        self.assertEqual(user.token_version, 1)
        self.assertEqual(user.phone, "+201039811349")
        self.assertIsNone(user.email_verified_at)
        self.assertFalse(SocialAccount.objects.exists())
