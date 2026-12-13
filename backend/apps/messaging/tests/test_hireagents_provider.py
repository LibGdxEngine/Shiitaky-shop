from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings

from apps.messaging.models import OutboundMessage
from apps.messaging.providers.hireagents import HireAgentsWhatsAppProvider
from apps.messaging.services import send_whatsapp_template

CONNECTIONS = {
    "support": {"channel_id": "101", "api_key": "test-secret-key"},
    "empty": {"channel_id": "", "api_key": ""},
}


def mock_client(response_json):
    client = MagicMock()
    client.__enter__.return_value = client
    response = MagicMock()
    response.json.return_value = response_json
    client.post.return_value = response
    return client


@override_settings(
    HIREAGENTS_BASE_URL="https://mudrikai.com/",
    HIREAGENTS_CONNECTIONS=CONNECTIONS,
    WHATSAPP_TEMPLATE_LANGUAGE="ar",
)
class HireAgentsProviderTests(TestCase):
    @patch("apps.messaging.providers.hireagents.httpx.Client")
    def test_request_matches_mudrik_contract(self, client_cls):
        client = mock_client({"id": "wamid.1"})
        client_cls.return_value = client

        provider = HireAgentsWhatsAppProvider(CONNECTIONS["support"])
        result = provider.send_template(
            to="+201012345678", template_name="order_confirmation", params=["أحمد", "SK-ABC234", 350],
            language="ar", idempotency_key="order-1-confirmation",
        )

        self.assertEqual(result, {"id": "wamid.1"})
        url = client.post.call_args.args[0]
        kwargs = client.post.call_args.kwargs
        self.assertEqual(url, "https://mudrikai.com/api/v1/channels/101/messages/")
        self.assertEqual(kwargs["headers"]["X-Api-Key"], "test-secret-key")
        self.assertNotIn("Authorization", kwargs["headers"])
        self.assertEqual(kwargs["headers"]["Idempotency-Key"], "order-1-confirmation")
        self.assertEqual(kwargs["json"], {
            "to": "+201012345678",
            "template": {"name": "order_confirmation", "language": "ar", "params": ["أحمد", "SK-ABC234", "350"]},
        })

    @patch("apps.messaging.providers.hireagents.httpx.Client")
    def test_missing_credentials_never_call_the_api(self, client_cls):
        result = HireAgentsWhatsAppProvider(CONNECTIONS["empty"]).send_template(
            to="+201012345678", template_name="t", params=[], language="ar",
        )
        self.assertEqual(result["status"], "mock_sent")
        client_cls.assert_not_called()

    @patch("apps.messaging.providers.hireagents.httpx.Client")
    def test_service_logs_and_deduplicates_by_key(self, client_cls):
        client_cls.return_value = mock_client({"id": "wamid.2"})
        for _ in range(2):
            send_whatsapp_template(
                to="+201012345678", template_name="order_confirmation", params=["x"],
                connection_name="support", idempotency_key="order-2-confirmation",
            )
        self.assertEqual(client_cls.return_value.post.call_count, 1)
        message = OutboundMessage.objects.get(idempotency_key="order-2-confirmation")
        self.assertEqual(message.status, OutboundMessage.Status.SENT)
        self.assertEqual(message.provider_message_id, "wamid.2")
        self.assertEqual(message.connection, "support")
