import logging

import httpx
from celery import shared_task
from django.conf import settings

logger = logging.getLogger(__name__)

REVALIDATE_TIMEOUT_S = 3.0
# Eager mode runs inside the admin request, so a down frontend must not stall the save.
EAGER_CONNECT_TIMEOUT_S = 1.0


@shared_task(
    bind=True,
    name='product.store.tasks.revalidate_frontend',
    autoretry_for=(),
    max_retries=3,
)
def revalidate_frontend(self, tags):
    """
    POSTs stale cache tags to the storefront's /api/revalidate endpoint.
    """
    secret = settings.REVALIDATE_SECRET
    if not secret:
        logger.info('revalidate.skipped_no_secret')
        return 0

    eager = bool(self.request.is_eager)
    timeout = httpx.Timeout(
        REVALIDATE_TIMEOUT_S,
        connect=EAGER_CONNECT_TIMEOUT_S if eager else REVALIDATE_TIMEOUT_S,
    )
    try:
        response = httpx.post(
            settings.NEXT_REVALIDATE_URL,
            json={'tags': list(tags)},
            headers={'x-revalidate-secret': secret},
            timeout=timeout,
        )
    except httpx.TransportError as exc:
        if eager:
            logger.warning('revalidate.skipped_unreachable')
            return 0
        raise self.retry(exc=exc, countdown=5)

    tag_list = list(tags)
    if response.status_code >= 500 and not eager:
        logger.warning('revalidate.failed', extra={'tags': tag_list, 'status': response.status_code})
        raise self.retry(exc=httpx.HTTPStatusError('revalidate failed', request=response.request, response=response), countdown=5)
    if response.status_code >= 400:
        logger.error('revalidate.failed', extra={'tags': tag_list, 'status': response.status_code})
        return 0
    logger.info('revalidate.sent', extra={'tags': tag_list, 'status': response.status_code})
    return len(tags)


@shared_task(
    bind=True,
    name='product.store.tasks.send_order_confirmation',
    max_retries=3,
    default_retry_delay=30,
)
def send_order_confirmation(self, order_id):
    """
    Sends the approved order-confirmation template to the customer's WhatsApp.

    Business-initiated messages must be templates, so this does nothing until
    WHATSAPP_ORDER_TEMPLATE names one approved on the support channel. The template's positional
    parameters are: customer name, order reference, order total.
    """
    from apps.common.tasks import idempotent
    from apps.messaging.services import send_whatsapp_template, whatsapp_connection_configured
    from product.store import whatsapp
    from product.store.models import Order

    template = settings.WHATSAPP_ORDER_TEMPLATE
    if not template or not whatsapp_connection_configured('support'):
        logger.info('order_confirmation.skipped_not_configured')
        return False

    order = Order.objects.filter(pk=order_id).first()
    if order is None:
        logger.warning('order_confirmation.order_missing', extra={'order_id': str(order_id)})
        return False

    key = self.idempotency_key(str(order_id))
    with idempotent(key, task_name=self.name, task_id=self.request.id) as guard:
        if guard.is_duplicate:
            return guard.result
        try:
            send_whatsapp_template(
                to=order.phone,
                template_name=template,
                params=[
                    order.customer_name,
                    order.reference,
                    f'{whatsapp.money(order.total)} {whatsapp.CURRENCY}',
                ],
                connection_name='support',
                idempotency_key=f'order-{order.pk}-confirmation',
            )
        except httpx.HTTPStatusError as exc:
            # A 4xx (bad number, unapproved template) will not fix itself; 5xx is worth a retry.
            if exc.response.status_code >= 500:
                raise self.retry(exc=exc)
            logger.warning('order_confirmation.rejected', extra={
                'order_id': str(order_id), 'status': exc.response.status_code,
            })
            guard.record(False)
            return False
        except httpx.TransportError as exc:
            raise self.retry(exc=exc)
        guard.record(True)
        return True
