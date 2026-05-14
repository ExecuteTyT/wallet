#!/usr/bin/env bash
# Daily encrypted Postgres backup → Backblaze B2.
# Crontab: 0 2 * * * /opt/hisab/scripts/backup.sh >> /var/log/hisab-backup.log 2>&1

set -euo pipefail

cd /opt/hisab
# shellcheck disable=SC1091
source .env

TS=$(date -u +%Y%m%dT%H%M)
DEST="/opt/hisab/backups/hisab-$TS.dump.age"

echo "[$(date -u +%F\ %T)] backup start"

if [ -z "${AGE_RECIPIENT:-}" ]; then
  echo "AGE_RECIPIENT not set in .env; aborting" >&2
  exit 1
fi

docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" \
  | age -r "$AGE_RECIPIENT" > "$DEST"

if command -v rclone >/dev/null 2>&1; then
  rclone copy "$DEST" b2:hisab-backups/ --quiet
fi

# Retention: 30 days local.
find /opt/hisab/backups -type f -name 'hisab-*.dump.age' -mtime +30 -delete

echo "[$(date -u +%F\ %T)] backup done: $DEST"
