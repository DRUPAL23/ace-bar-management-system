#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
BACKUP_DIR="${ABMS_BACKUP_DIR:-$ROOT_DIR/backups}"
RETENTION_DAYS="${ABMS_BACKUP_RETENTION_DAYS:-14}"
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$BACKUP_DIR/abms-$STAMP.sql.gz"
umask 077
docker compose --env-file .env -f deploy/docker-compose.vps.yml exec -T db \
  pg_dump -U abms -d abms --no-owner --no-privileges | gzip -9 > "$OUT"
test -s "$OUT"
gzip -t "$OUT"
find "$BACKUP_DIR" -type f -name 'abms-*.sql.gz' -mtime +"$RETENTION_DAYS" -delete
echo "Backup created and gzip-verified: $OUT"
