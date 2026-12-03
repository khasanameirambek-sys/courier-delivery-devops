#!/usr/bin/env bash
# ДҚ-ны дамптан қалпына келтіру
# Қолдану: ./scripts/restore.sh backups/courier_db_YYYYMMDD_HHMMSS.sql.gz
#          ./scripts/restore.sh latest
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a

FILE=${1:-}
[ -z "$FILE" ] && { echo "Қолдану: $0 <файл.sql.gz | latest>"; exit 1; }
[ "$FILE" = "latest" ] && FILE=$(ls -1t backups/courier_db_*.sql.gz | head -n1)
[ -f "$FILE" ] || { echo "Файл табылмады: $FILE"; exit 1; }

echo "Қалпына келтіру: $FILE"
read -r -p "Ағымдағы деректер ауыстырылады. Жалғастыру? [y/N] " ans
[ "${ans:-N}" = "y" ] || { echo "Тоқтатылды"; exit 0; }

echo "1) Қосымшаны тоқтату (жазу болмауы үшін)"
docker compose stop app

echo "2) Дампты жүктеу"
gunzip -c "$FILE" | docker exec -i courier_db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    -v ON_ERROR_STOP=1 -q

echo "3) Қосымшаны қайта іске қосу"
docker compose start app
sleep 5

echo "4) Тексеру"
docker exec courier_db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c \
  "SELECT 'couriers' AS table, COUNT(*) FROM couriers
   UNION ALL SELECT 'orders', COUNT(*) FROM orders
   UNION ALL SELECT 'status_history', COUNT(*) FROM status_history;"
curl -fsS http://localhost:${APP_PORT:-8000}/health && echo && echo "Қалпына келтіру сәтті"
