#!/usr/bin/env bash
# Mandatory after every deploy: the frontend image is built without a backend, so `/` ships with
# fallback data until Django tells Next to revalidate every cached storefront page.
# Usage: scripts/storefront-refresh.sh [compose-file]   (default: docker-compose.yml)
set -euo pipefail
cd "$(dirname "$0")/.."
compose_file="${1:-docker-compose.yml}"
docker compose -f "$compose_file" exec -T backend python manage.py revalidate_storefront --all
