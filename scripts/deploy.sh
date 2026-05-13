#!/usr/bin/env bash
# Trigger a deploy: pull latest images, run migrations, restart services.
# Run from /opt/hisab on the production server.

set -euo pipefail

cd "$(dirname "$0")/.."

COMPOSE="docker compose -f docker-compose.prod.yml"

echo "==> pulling images"
$COMPOSE pull

echo "==> running migrations"
$COMPOSE up -d postgres redis
$COMPOSE run --rm api alembic upgrade head

echo "==> restarting services"
$COMPOSE up -d

echo "==> health check"
sleep 3
curl -fsS https://api.hisab.app/health || {
  echo "health check failed" >&2
  $COMPOSE logs --tail=50 api
  exit 1
}

echo "==> deploy ok"
$COMPOSE ps
