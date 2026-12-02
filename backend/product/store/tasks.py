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
