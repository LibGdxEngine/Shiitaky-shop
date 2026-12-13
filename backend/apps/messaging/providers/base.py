from typing import Any, Dict, List, Protocol


class WhatsAppProvider(Protocol):
    """
    Protocol definition for any WhatsApp provider adapter.
    Decouples consumer code from provider-specific APIs (HireAgents, Twilio, Meta Cloud API, etc.).
    """

    def send_template(
        self,
        *,
        to: str,
        template_name: str,
        params: List[str],
        language: str,
        idempotency_key: str | None = None,
    ) -> Dict[str, Any]:
        """
        Send an approved WhatsApp template, filling its positional parameters in order.
        """
        ...
