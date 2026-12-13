import hashlib
import hmac
import logging
import secrets
import time
from core.api_errors import error_response
from django.conf import settings
from django.db import transaction
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from apps.integrations.tasks import process_hireagents_event
from .models import WebhookEvent

logger = logging.getLogger(__name__)


def verify_signature_v2(
    raw_body: bytes,
    header: str | None,
    secret: str,
    *,
    tolerance: int | None = None,
    now: float | None = None,
) -> bool:
    """
    Verify an ``X-HireAgents-Signature-V2: t=<unix>,v1=<hex>`` header.

    v1 must equal HMAC-SHA256(secret, "<t>." + raw body). A timestamp further than ``tolerance``
    seconds from now is rejected, so a captured request cannot be replayed later.
    """
    if not secret or not header:
        return False

    parts = {}
    for item in header.split(","):
        key, sep, value = item.strip().partition("=")
        if sep:
            parts.setdefault(key, []).append(value)

    timestamps = parts.get("t") or []
    signatures = parts.get("v1") or []
    if len(timestamps) != 1 or not signatures:
        return False
    try:
        timestamp = int(timestamps[0])
    except ValueError:
        return False

    tolerance = settings.HIREAGENTS_WEBHOOK_TOLERANCE_S if tolerance is None else tolerance
    current = time.time() if now is None else now
    if abs(current - timestamp) > tolerance:
        return False

    expected = hmac.new(
        secret.encode("utf-8"),
        f"{timestamps[0]}.".encode("utf-8") + raw_body,
        hashlib.sha256,
    ).hexdigest()
    # Several v1 values can be present while the provider rotates secrets.
    return any(hmac.compare_digest(expected, candidate) for candidate in signatures)


def _api_key_matches(received: str, expected: str) -> bool:
    return bool(expected and received) and secrets.compare_digest(received, expected)


@api_view(["POST"])
@permission_classes([AllowAny])
def hireagents_webhook_view(request, connection: str):
    """
    Webhook receiver endpoint for HireAgents events:
    POST /api/v1/webhooks/hireagents/<str:connection>/

    Verifies the V2 signature (or a static API key), persists WebhookEvent to database,
    enqueues asynchronous Celery processing, and returns HTTP 200 immediately.
    """
    connections = getattr(settings, "HIREAGENTS_CONNECTIONS", {})
    conn_config = connections.get(connection)

    if not conn_config:
        logger.warning("HireAgents webhook received for unknown connection: '%s'", connection)
        return error_response(
            "not_found", f"Unknown connection '{connection}'",
            status=status.HTTP_404_NOT_FOUND,
        )

    # Mudrik signs every delivery; a static X-Api-Key is accepted as an alternative when set.
    signing_secret = conn_config.get("webhook_signing_secret", "")
    expected_api_key = conn_config.get("webhook_api_key", "")

    if signing_secret or expected_api_key:
        signed = signing_secret and verify_signature_v2(
            request.body, request.headers.get("X-HireAgents-Signature-V2"), signing_secret,
        )
        keyed = _api_key_matches(request.headers.get("X-Api-Key", ""), expected_api_key)
        if not (signed or keyed):
            logger.warning("Rejected unauthenticated HireAgents webhook for '%s'", connection)
            return error_response(
                "authentication_failed", "Unauthorized: invalid or missing webhook signature",
                status=status.HTTP_401_UNAUTHORIZED,
            )
    elif not settings.DEBUG:
        # With no secret configured nothing can be verified, so production refuses everything.
        logger.warning("HireAgents webhook '%s' has no signing secret configured", connection)
        return error_response(
            "authentication_failed", "Webhook verification is not configured",
            status=status.HTTP_401_UNAUTHORIZED,
        )

    payload = request.data if isinstance(request.data, dict) else {}
    event_type = payload.get("event") or payload.get("event_type") or payload.get("type") or "generic"
    provider_event_id = str(payload.get("id") or payload.get("event_id") or "")

    event_defaults = {
        "event_type": event_type,
        "payload": payload,
        "status": WebhookEvent.Status.PENDING,
    }

    # A redelivered event reuses the stored row rather than queueing a second time.
    if provider_event_id:
        event, created = WebhookEvent.objects.get_or_create(
            provider="hireagents",
            connection=connection,
            provider_event_id=provider_event_id,
            defaults=event_defaults,
        )
    else:
        event = WebhookEvent.objects.create(
            provider="hireagents",
            connection=connection,
            provider_event_id=None,
            **event_defaults,
        )
        created = True

    if created:
        transaction.on_commit(lambda: process_hireagents_event.delay(str(event.id)))
    else:
        logger.info("Duplicate HireAgents event %s ignored", provider_event_id)

    return Response(
        {"status": "received", "event_id": str(event.id)},
        status=status.HTTP_200_OK,
    )
