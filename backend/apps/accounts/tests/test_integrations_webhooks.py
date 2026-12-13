import hashlib
import hmac
import json
import time
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from apps.integrations.hireagents.models import WebhookEvent
from apps.integrations.hireagents.webhooks import verify_signature_v2
from apps.integrations.tasks import process_hireagents_event
from apps.messaging.models import OutboundMessage


TEST_CONNECTIONS = {
    "auth": {
        "channel_id": "14",
        "api_key": "test-api-key",
        "webhook_api_key": "test-auth-webhook-secret-key",
        "webhook_signing_secret": "",
    },
}


@override_settings(HIREAGENTS_CONNECTIONS=TEST_CONNECTIONS)
class HireAgentsWebhookTests(TestCase):
    def test_unknown_connection_returns_404(self):
        url = reverse("hireagents-webhooks:webhook", kwargs={"connection": "nonexistent"})
        res = self.client.post(url, {}, content_type="application/json")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(res.json()["error"]["code"], "not_found")

    def test_invalid_api_key_returns_401(self):
        url = reverse("hireagents-webhooks:webhook", kwargs={"connection": "auth"})
        res = self.client.post(
            url,
            {"event": "message.sent"},
            content_type="application/json",
            HTTP_X_API_KEY="wrong-key",
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res.json()["error"]["code"], "authentication_failed")

    @patch("apps.integrations.hireagents.webhooks.process_hireagents_event.delay")
    def test_valid_webhook_persists_event_and_enqueues_worker(self, mock_delay):
        url = reverse("hireagents-webhooks:webhook", kwargs={"connection": "auth"})
        payload = {
            "id": "msg_evt_12345",
            "event": "message.sent",
            "to": "+201039811349",
            "status": "delivered",
        }
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(
                url,
                payload,
                content_type="application/json",
                HTTP_X_API_KEY="test-auth-webhook-secret-key",
            )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("event_id", res.data)

        # Check DB persistence
        event = WebhookEvent.objects.get(id=res.data["event_id"])
        self.assertEqual(event.provider, "hireagents")
        self.assertEqual(event.connection, "auth")
        self.assertEqual(event.event_type, "message.sent")
        self.assertEqual(event.status, WebhookEvent.Status.PENDING)
        self.assertEqual(event.payload["to"], "+201039811349")

        # Celery task enqueued
        mock_delay.assert_called_once_with(str(event.id))

    def test_process_hireagents_event_handler(self):
        event = WebhookEvent.objects.create(
            provider="hireagents",
            connection="auth",
            provider_event_id="evt_abc_1",
            event_type="message.sent",
            payload={"id": "msg_1", "to": "+201039811349"},
            status=WebhookEvent.Status.PENDING,
        )
        success = process_hireagents_event(str(event.id))
        self.assertTrue(success)

        event.refresh_from_db()
        self.assertEqual(event.status, WebhookEvent.Status.PROCESSED)
        self.assertIsNotNone(event.processed_at)

    def test_reprocessing_an_event_is_a_no_op(self):
        event = WebhookEvent.objects.create(
            provider="hireagents",
            connection="auth",
            provider_event_id="evt_abc_2",
            event_type="message.sent",
            payload={"id": "msg_2"},
            status=WebhookEvent.Status.PENDING,
        )
        self.assertTrue(process_hireagents_event(str(event.id)))
        self.assertFalse(process_hireagents_event(str(event.id)))

    @patch("apps.integrations.hireagents.webhooks.process_hireagents_event.delay")
    def test_replayed_delivery_is_stored_and_queued_once(self, mock_delay):
        url = reverse("hireagents-webhooks:webhook", kwargs={"connection": "auth"})
        payload = {"id": "msg_evt_dupe", "event": "message.sent"}

        for _ in range(2):
            with self.captureOnCommitCallbacks(execute=True):
                res = self.client.post(
                    url,
                    payload,
                    content_type="application/json",
                    HTTP_X_API_KEY="test-auth-webhook-secret-key",
                )
            self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.assertEqual(WebhookEvent.objects.filter(provider_event_id="msg_evt_dupe").count(), 1)
        mock_delay.assert_called_once()


SIGNING_SECRET = "whsec_test_signing_secret"
SIGNED_CONNECTIONS = {
    "support": {
        "channel_id": "101",
        "api_key": "test-api-key",
        "webhook_api_key": "",
        "webhook_signing_secret": SIGNING_SECRET,
    },
    "unconfigured": {
        "channel_id": "101",
        "api_key": "test-api-key",
        "webhook_api_key": "",
        "webhook_signing_secret": "",
    },
}


def sign_v2(body: bytes, timestamp: int, secret: str = SIGNING_SECRET) -> str:
    digest = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


class VerifySignatureV2Tests(TestCase):
    body = b'{"event":"message.failed"}'

    def test_valid_signature(self):
        now = 1_800_000_000
        self.assertTrue(verify_signature_v2(self.body, sign_v2(self.body, now), SIGNING_SECRET, now=now))

    def test_tampered_body_fails(self):
        now = 1_800_000_000
        header = sign_v2(self.body, now)
        self.assertFalse(verify_signature_v2(self.body + b" ", header, SIGNING_SECRET, now=now))

    def test_wrong_secret_fails(self):
        now = 1_800_000_000
        self.assertFalse(verify_signature_v2(self.body, sign_v2(self.body, now, "other"), SIGNING_SECRET, now=now))

    def test_stale_timestamp_fails(self):
        now = 1_800_000_000
        header = sign_v2(self.body, now - 301)
        self.assertFalse(verify_signature_v2(self.body, header, SIGNING_SECRET, now=now, tolerance=300))

    def test_malformed_headers_fail(self):
        for header in (None, "", "v1=abc", "t=abc,v1=abc", "t=1,t=2,v1=abc", "garbage"):
            self.assertFalse(verify_signature_v2(self.body, header, SIGNING_SECRET, now=1))

    def test_any_matching_v1_passes_during_rotation(self):
        now = 1_800_000_000
        good = sign_v2(self.body, now).split(",v1=")[1]
        header = f"t={now},v1={'0' * 64},v1={good}"
        self.assertTrue(verify_signature_v2(self.body, header, SIGNING_SECRET, now=now))


@override_settings(HIREAGENTS_CONNECTIONS=SIGNED_CONNECTIONS)
class SignedWebhookTests(TestCase):
    def post(self, connection, body: bytes, **headers):
        url = reverse("hireagents-webhooks:webhook", kwargs={"connection": connection})
        return self.client.post(url, body, content_type="application/json", **headers)

    @patch("apps.integrations.hireagents.webhooks.process_hireagents_event.delay")
    def test_signed_delivery_is_accepted(self, mock_delay):
        body = json.dumps({"id": "evt_signed_1", "event": "message.failed"}).encode()
        with self.captureOnCommitCallbacks(execute=True):
            res = self.post("support", body, HTTP_X_HIREAGENTS_SIGNATURE_V2=sign_v2(body, int(time.time())))
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.content)
        mock_delay.assert_called_once()

    def test_unsigned_delivery_is_rejected(self):
        body = json.dumps({"id": "evt_signed_2", "event": "message.failed"}).encode()
        res = self.post("support", body)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res.json()["error"]["code"], "authentication_failed")
        self.assertFalse(WebhookEvent.objects.exists())

    def test_bad_signature_is_rejected(self):
        body = json.dumps({"id": "evt_signed_3", "event": "message.failed"}).encode()
        header = sign_v2(body, int(time.time()), "wrong-secret")
        res = self.post("support", body, HTTP_X_HIREAGENTS_SIGNATURE_V2=header)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(DEBUG=False)
    def test_connection_without_secret_is_rejected_in_production(self):
        res = self.post("unconfigured", b'{"event":"message.sent"}')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class MessageFailedHandlerTests(TestCase):
    def make_event(self, payload):
        return WebhookEvent.objects.create(
            provider="hireagents", connection="support", provider_event_id=None,
            event_type="message.failed", payload=payload,
        )

    def test_marks_outbound_message_failed(self):
        message = OutboundMessage.objects.create(
            connection="support", destination="+201012345678", template_name="order_confirmation",
            status=OutboundMessage.Status.SENT, provider_message_id="wamid.123",
        )
        event = self.make_event({
            "id": "evt_1", "event": "message.failed",
            "data": {"message_id": "wamid.123", "error": {"message": "Recipient not on WhatsApp"}},
        })
        self.assertTrue(process_hireagents_event(str(event.id)))
        message.refresh_from_db()
        self.assertEqual(message.status, OutboundMessage.Status.FAILED)
        self.assertEqual(message.error_message, "Recipient not on WhatsApp")
        event.refresh_from_db()
        self.assertEqual(event.status, WebhookEvent.Status.PROCESSED)

    def test_top_level_event_id_is_not_mistaken_for_message_id(self):
        message = OutboundMessage.objects.create(
            connection="support", destination="+201012345678",
            status=OutboundMessage.Status.SENT, provider_message_id="evt_2",
        )
        event = self.make_event({"id": "evt_2", "event": "message.failed"})
        self.assertTrue(process_hireagents_event(str(event.id)))
        message.refresh_from_db()
        self.assertEqual(message.status, OutboundMessage.Status.SENT)
