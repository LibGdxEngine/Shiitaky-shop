# Mandatory after every deploy: the frontend image is built without a backend, so `/` ships with
# fallback data until Django tells Next to revalidate every cached storefront page.
# Usage: scripts\storefront-refresh.ps1 [compose-file]   (default: docker-compose.yml)
param([string]$ComposeFile = "docker-compose.yml")
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
docker compose -f $ComposeFile exec -T backend python manage.py revalidate_storefront --all
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
