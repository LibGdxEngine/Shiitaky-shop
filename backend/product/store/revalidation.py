"""
Tells the Next.js storefront which cached data tags went stale after a committed change.

Every entry point defers to ``transaction.on_commit(robust=True)`` and enqueues through a
guarded ``.delay``: a rolled-back save never revalidates, and a down broker never turns a
committed admin save into a 500.
"""

import logging
from contextlib import contextmanager
from contextvars import ContextVar

from django.db import transaction

logger = logging.getLogger(__name__)

_suppressed = ContextVar('store_revalidation_suppressed', default=False)


@contextmanager
def suppress_revalidation():
    """
    Silences revalidation inside the block, e.g. for the bulk importer, which revalidates once at the end.
    """
    token = _suppressed.set(True)
    try:
        yield
    finally:
        _suppressed.reset(token)


def is_suppressed():
    return _suppressed.get()


def revalidate(tags):
    """
    Schedules one revalidation request for ``tags`` after the current transaction commits.
    """
    tags = sorted({tag for tag in tags if tag})
    if not tags or is_suppressed():
        return
    transaction.on_commit(lambda: _enqueue(tags), robust=True)


def safe_delay(task, *args, failure_event, log_extra=None, **kwargs):
    """
    ``task.delay(...)`` that logs ``failure_event`` instead of raising when the broker is down.
    Callers run it after commit, so the data is already saved and only the side effect is lost.
    """
    try:
        task.delay(*args, **kwargs)
    except Exception as exc:
        logger.warning(failure_event, extra={'error': type(exc).__name__, **(log_extra or {})})


def _enqueue(tags):
    from .tasks import revalidate_frontend

    safe_delay(revalidate_frontend, tags, failure_event='revalidate.enqueue_failed', log_extra={'tags': tags})


def product_tags(slugs):
    return ['catalog', *(f'product:{slug}' for slug in slugs if slug)]


def revalidate_products(ids):
    """
    One revalidation for a set of products: the catalog tag plus each product's own tag.
    """
    from .models import Product

    ids = list(ids)
    if not ids:
        return
    slugs = Product.objects.filter(pk__in=ids).values_list('slug', flat=True)
    revalidate(product_tags(slugs))
