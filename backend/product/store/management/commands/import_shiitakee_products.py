import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from product.store.importer import ShiitakeeImporter

# Repo-root checkout first, then the read-only Docker mounts (docker-compose.yml).
SEARCH_ROOTS = (settings.BASE_DIR.parent, Path('/app/import'))
HOME_SEED = Path(__file__).resolve().parents[2] / 'fixtures' / 'home_seed.json'
HOME_IMAGE_DIRS = (
    settings.BASE_DIR.parent / 'frontend' / 'public' / 'shiitakee' / 'img',
    Path('/app/import/shiitakee_img'),
)


def _resolve(value, relative):
    if value:
        return Path(value)
    for root in SEARCH_ROOTS:
        candidate = root / relative
        if candidate.exists():
            return candidate
    return SEARCH_ROOTS[0] / relative


class Command(BaseCommand):
    help = 'Imports (or re-syncs) the shiitakee catalog from products.json and its local images. Idempotent.'

    def add_arguments(self, parser):
        parser.add_argument('--source', help='Path to products.json (default: shiitakee_products/products.json).')
        parser.add_argument('--images', help='Directory of <image_id>.(png|jpg) files (default: shiitakee_products/images).')
        parser.add_argument('--seed-home', action='store_true', help='Apply store/fixtures/home_seed.json (hero, bestsellers, home categories).')
        parser.add_argument('--skip-images', action='store_true', help='Do not import product images.')
        parser.add_argument('--dry-run', action='store_true', help='Run everything, then roll back; writes no files and sends no revalidation.')
        parser.add_argument('--limit', type=int, help='Import only the first N products.')

    def handle(self, *args, **options):
        source = _resolve(options['source'], 'shiitakee_products/products.json')
        if not source.is_file():
            raise CommandError(f'source not found: {source}')
        images = _resolve(options['images'], 'shiitakee_products/images')
        home_images = next((path for path in HOME_IMAGE_DIRS if path.is_dir()), None)

        importer = ShiitakeeImporter(
            source,
            images,
            skip_images=options['skip_images'],
            dry_run=options['dry_run'],
            limit=options['limit'],
            home_seed=HOME_SEED if options['seed_home'] else None,
            home_images_dir=home_images,
        )
        started = time.monotonic()
        try:
            stats = importer.run()
        except (OSError, ValueError) as exc:
            raise CommandError(f'import failed: {exc}') from exc
        elapsed = time.monotonic() - started

        for message in importer.warnings:
            self.stderr.write(self.style.WARNING(f'warning: {message}'))
        for section, counts in stats.items():
            if counts:
                summary = ', '.join(f'{key}={value}' for key, value in sorted(counts.items()))
                self.stdout.write(f'{section}: {summary}')
        prefix = 'DRY RUN (rolled back): ' if options['dry_run'] else ''
        self.stdout.write(self.style.SUCCESS(f'{prefix}done in {elapsed:.1f}s, {len(importer.warnings)} warning(s)'))
