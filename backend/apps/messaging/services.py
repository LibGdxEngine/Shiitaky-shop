import logging
from typing import Any, Dict, List
from django.conf import settings
from .models import OutboundMessage
from .providers.base import WhatsAppProvider
from .providers.hireagents import HireAgentsWhatsAppProvider

logger = logging.getLogger(__name__)


def get_whatsapp_provider(connection_name: str = "support") -> WhatsAppProvider:
    """
    Factory to retrieve the WhatsApp provider configured for a named connection.
    Defaults to the 'support' connection.
    """
    connections = getattr(settings, "HIREAGENTS_CONNECTIONS", {})
    connection_config = connections.get(connection_name, {})
    return HireAgentsWhatsAppProvider(connection=connection_config)


def whatsapp_connection_configured(connection_name: str) -> bool:
    connection = getattr(settings, "HIREAGENTS_CONNECTIONS", {}).get(connection_name, {})
    return bool(connection.get("channel_id") and connection.get("api_key"))


def send_whatsapp_template(
    *,
    to: str,
    template_name: str,
    params: List[str],
    connection_name: str,
    idempotency_key: str | None = None,
) -> Dict[str, Any]:
    """
    Send an approved WhatsApp template and keep an OutboundMessage log of the attempt.

    Passing an idempotency_key makes the call safe to repeat: a key that already reached the
    provider returns the original result instead of sending a second message. The key is also
    forwarded to the provider as its Idempotency-Key header.
    """
    log_defaults = {
        "provider": "hireagents",
        "connection": connection_name,
        "channel": "whatsapp",
        "destination": to,
        "template_name": template_name,
        "status": OutboundMessage.Status.QUEUED,
    }

    if idempotency_key:
        message_log, _ = OutboundMessage.objects.get_or_create(
            idempotency_key=idempotency_key,
            defaults=log_defaults,
        )
        if message_log.status == OutboundMessage.Status.SENT:
            logger.info(
                "WhatsApp message for key %s was already sent; skipping provider call",
                idempotency_key,
            )
            return {"id": message_log.provider_message_id, "deduplicated": True}
    else:
        message_log = OutboundMessage.objects.create(**log_defaults)

    try:
        provider = get_whatsapp_provider(connection_name=connection_name)
        result = provider.send_template(
            to=to,
            template_name=template_name,
            params=params,
            language=settings.WHATSAPP_TEMPLATE_LANGUAGE,
            idempotency_key=idempotency_key,
        )

        message_log.status = OutboundMessage.Status.SENT
        message_log.provider_message_id = str(result.get("id") or result.get("message_id") or "")
        message_log.save(update_fields=["status", "provider_message_id", "updated_at"])
        return result
    except Exception as exc:
        message_log.status = OutboundMessage.Status.FAILED
        message_log.error_message = str(exc)
        message_log.save(update_fields=["status", "error_message", "updated_at"])
        logger.error("Failed to send WhatsApp template %s (%s)", template_name, type(exc).__name__)
        raise

