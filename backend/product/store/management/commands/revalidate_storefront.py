import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

STOREFRONT_TAGS = ('catalog', 'blog', 'geo')
TIMEOUT_S = 10.0


class Command(BaseCommand):
    help = (
        'Tells the Next.js storefront to drop its cached pages. Mandatory after a deploy, because the '
        'frontend image is built without a backend. Called by scripts/storefront-refresh.sh/.ps1.'
    )

    def add_arguments(self, parser):
        parser.add_argument('tags', nargs='*', choices=STOREFRONT_TAGS, help='Tags to revalidate.')
        parser.add_argument('--all', action='store_true', help='Every cached page and every storefront tag.')

    def handle(self, *args, **options):
        tags = list(STOREFRONT_TAGS) if options['all'] else sorted(set(options['tags']))
        if not tags:
            raise CommandError('Pass one or more of catalog/blog/geo, or --all.')
        if not settings.REVALIDATE_SECRET:
            raise CommandError('REVALIDATE_SECRET is not set.')
        if options['all']:
            self._post({'all': True})
        self._post({'tags': tags})
        self.stdout.write(self.style.SUCCESS(f'Revalidated: {"all, " if options["all"] else ""}{", ".join(tags)}'))

    def _post(self, payload):
        try:
            response = httpx.post(
                settings.NEXT_REVALIDATE_URL,
                json=payload,
                headers={'x-revalidate-secret': settings.REVALIDATE_SECRET},
                timeout=TIMEOUT_S,
            )
        except httpx.HTTPError as exc:
            raise CommandError(f'Storefront unreachable at {settings.NEXT_REVALIDATE_URL}: {type(exc).__name__}') from exc
        if response.status_code >= 400:
            raise CommandError(f'Storefront refused the revalidation (HTTP {response.status_code}).')
