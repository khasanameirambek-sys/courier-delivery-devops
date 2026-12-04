#!/usr/bin/env bash
# PostgreSQL ДҚ-ның SQL-дампын жасау (gzip), соңғы 7 көшірмені сақтау
# cron мысалы (күн сайын 02:00):
#   0 2 * * * /path/to/courier-delivery-devops/scripts/backup.sh >> /var/log/courier_backup.log 2>&1
set -euo pipefail
cd "$(dirname "$0")/.."

set -a; source .env; set +a
BACKUP_DIR="backups"
KEEP=${BACKUP_KEEP:-7}
TS=$(date +%Y%m%d_%H%M%S)
FILE="${BACKUP_DIR}/courier_db_${TS}.sql.gz"
mkdir -p "$BACKUP_DIR"

echo "[$(date '+%F %T')] Бэкап басталды -> $FILE"
docker exec courier_db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    --clean --if-exists --no-owner | gzip > "$FILE"

# Тұтастықты тексеру
gzip -t "$FILE"
SIZE=$(du -h "$FILE" | cut -f1)
TABLES=$(zcat "$FILE" | grep -c "^CREATE TABLE" || true)
echo "[$(date '+%F %T')] Дайын: $FILE ($SIZE, кестелер: $TABLES)"

# Ротация: ескі көшірмелерді жою
ls -1t ${BACKUP_DIR}/courier_db_*.sql.gz | tail -n +$((KEEP + 1)) | xargs -r rm -f
echo "[$(date '+%F %T')] Сақталған көшірмелер саны: $(ls -1 ${BACKUP_DIR}/courier_db_*.sql.gz | wc -l)"
