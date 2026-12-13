import logging
from typing import Any, Dict, List
import httpx
from django.conf import settings

logger = logging.getLogger(__name__)


class HireAgentsWhatsAppProvider:
    """
    HireAgents (Mudrik) WhatsApp provider adapter implementing the WhatsAppProvider protocol.

    POST {base}/api/v1/channels/<channel_id>/messages/ with an X-Api-Key header. A 200 only means
    the message was accepted: WhatsApp can still reject it, which arrives as a message.failed webhook.
    """

    def __init__(self, connection: Dict[str, Any]):
        self.base_url = getattr(settings, "HIREAGENTS_BASE_URL", "https://mudrikai.com").rstrip("/")
        self.channel_id = connection.get("channel_id", "")
        self.api_key = connection.get("api_key", "")

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.channel_id)

    def send_template(
        self,
        *,
        to: str,
        template_name: str,
        params: List[str],
        language: str,
        idempotency_key: str | None = None,
    ) -> Dict[str, Any]:
        url = f"{self.base_url}/api/v1/channels/{self.channel_id}/messages/"

        payload = {
            "to": to,
            "template": {
                "name": template_name,
                "language": language,
                "params": [str(param) for param in params],
            },
        }

        headers = {
            "X-Api-Key": self.api_key,
            "Content-Type": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        # Without live credentials (development, tests), log and return a mock response.
        if not self.is_configured:
            logger.warning("HireAgents credentials missing; using development mock dispatch.")
            return {
                "status": "mock_sent",
                "to": to,
                "template": template_name,
                "params": payload["template"]["params"],
            }

        logger.info("Sending HireAgents WhatsApp template %s", template_name)
        with httpx.Client(timeout=10.0) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()
