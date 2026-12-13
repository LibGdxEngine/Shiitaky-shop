from unittest.mock import patch
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.accounts.models import User, UserStatus, VerificationChallenge
from apps.accounts.services.verification import compute_code_digest


class AuthAPITests(APITestCase):
    @patch("apps.notifications.tasks.send_email.delay")
    def test_password_recovery_and_reset_flow(self, mock_send):
        user = User.objects.create_user(
            email="recover@example.com",
            phone="+201055556666",
            password="OldPassword123!",
            status=UserStatus.ACTIVE,
        )
        user.phone_verified_at = user.created_at
        user.save()

        # Step 1: Request forgot password
        forgot_url = reverse("auth:password_forgot")
        forgot_res = self.client.post(forgot_url, {"identifier": "recover@example.com"}, format="json")
        self.assertEqual(forgot_res.status_code, status.HTTP_200_OK)
        challenge_id = forgot_res.data.get("challenge_id")
        self.assertIsNotNone(challenge_id)

        # Step 2: Verify reset OTP
        challenge = VerificationChallenge.objects.get(id=challenge_id)
        challenge.code_digest = compute_code_digest("654321")
        challenge.save()

        verify_url = reverse("auth:password_reset_verify")
        verify_res = self.client.post(
            verify_url,
            {"challenge_id": challenge_id, "code": "654321"},
            format="json",
        )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)
        reset_token = verify_res.data["reset_token"]

        # Step 3: Complete reset with new password
        reset_url = reverse("auth:password_reset_confirm")
        reset_res = self.client.post(
            reset_url,
            {"reset_token": reset_token, "new_password": "BrandNewPassword123!"},
            format="json",
        )
        self.assertEqual(reset_res.status_code, status.HTTP_200_OK)

        # Old password no longer works
        old_login = self.client.post(
            reverse("auth:login"),
            {"identifier": "recover@example.com", "password": "OldPassword123!"},
            format="json",
        )
        self.assertEqual(old_login.status_code, status.HTTP_401_UNAUTHORIZED)

        # New password works
        new_login = self.client.post(
            reverse("auth:login"),
            {"identifier": "recover@example.com", "password": "BrandNewPassword123!"},
            format="json",
        )
        self.assertEqual(new_login.status_code, status.HTTP_200_OK)

    def test_whatsapp_code_endpoints_are_gone(self):
        for path in (
            "/api/v1/auth/signup/",
            "/api/v1/auth/verification/confirm/",
            "/api/v1/auth/verification/resend/",
            "/api/v1/auth/phone/change/",
            "/api/v1/auth/phone/change/confirm/",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.post(path, {}, format="json").status_code, status.HTTP_404_NOT_FOUND)
