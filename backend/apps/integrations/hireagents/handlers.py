import logging

from django.utils import timezone

from .models import WebhookEvent

logger = logging.getLogger(__name__)


def _event_data(event: WebhookEvent) -> dict:
    payload = event.payload if isinstance(event.payload, dict) else {}
    data = payload.get("data")
    return data if isinstance(data, dict) else payload


def _failed_message_id(event: WebhookEvent) -> str:
    """
    The provider's message id. The top-level ``id`` is the event's own id, so it is only used when
    the message fields sit in a nested ``data`` object.
    """
    payload = event.payload if isinstance(event.payload, dict) else {}
    data = _event_data(event)
    message = data.get("message") if isinstance(data.get("message"), dict) else {}
    candidates = [message.get("id"), data.get("message_id"), message.get("message_id")]
    if data is not payload:
        candidates.append(data.get("id"))
    return next((str(value) for value in candidates if value), "")


def _failure_reason(event: WebhookEvent) -> str:
    data = _event_data(event)
    error = data.get("error")
    if isinstance(error, dict):
        error = error.get("message") or error.get("title") or error.get("code")
    reason = error or data.get("reason") or data.get("status") or "WhatsApp rejected the message"
    return str(reason)[:1000]


def handle_message_sent(event: WebhookEvent) -> None:
    logger.info("HireAgents message.sent event processed")

def handle_message_received(event: WebhookEvent) -> None:
    logger.info("HireAgents message.received event processed")

def handle_message_failed(event: WebhookEvent) -> None:
    """
    WhatsApp can reject a message seconds after the API accepted it: mark our log row failed.
    """
    from apps.messaging.models import OutboundMessage

    message_id = _failed_message_id(event)
    reason = _failure_reason(event)
    updated = 0
    if message_id:
        updated = OutboundMessage.objects.filter(provider_message_id=message_id).update(
            status=OutboundMessage.Status.FAILED, error_message=reason, updated_at=timezone.now(),
        )
    logger.warning(
        "HireAgents message.failed (message %s, %d log row(s) updated): %s",
        message_id or "unknown", updated, reason,
    )

def handle_contact_created(event: WebhookEvent) -> None:
    logger.info("HireAgents contact.created event processed")

def handle_contact_updated(event: WebhookEvent) -> None:
    logger.info("HireAgents contact.updated event processed")

def handle_opportunity_stage_changed(event: WebhookEvent) -> None:
    logger.info("HireAgents opportunity.stage_changed event processed")

HANDLERS = {
    "message.sent": handle_message_sent,
    "message.received": handle_message_received,
    "message.failed": handle_message_failed,
    "contact.created": handle_contact_created,
    "contact.updated": handle_contact_updated,
    "opportunity.stage_changed": handle_opportunity_stage_changed,
}
