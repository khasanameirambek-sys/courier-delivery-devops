#!/usr/bin/env bash
# Инфрақұрылым күйін тексеру: контейнерлер, health, ресурстар, қателер
set -uo pipefail
cd "$(dirname "$0")/.."

PORT=$(grep -E '^APP_PORT=' .env 2>/dev/null | cut -d= -f2); PORT=${PORT:-8000}

echo "===== Контейнерлер (docker compose ps) ====="
docker compose ps

echo; echo "===== Docker healthcheck күйі ====="
for c in courier_app courier_db; do
    st=$(docker inspect -f '{{.State.Health.Status}}' "$c" 2>/dev/null || echo "жоқ")
    printf "%-14s %s\n" "$c" "$st"
done

echo; echo "===== /health эндпоинті ====="
if curl -fsS --max-time 3 "http://localhost:${PORT}/health"; then
    echo; echo "API: ҚОЛЖЕТІМДІ"
else
    echo "API: ҚОЛЖЕТІМСІЗ"; EXIT=1
fi

echo; echo "===== Ресурстар (docker stats) ====="
docker stats --no-stream --format \
  "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}" \
  courier_app courier_db

echo; echo "===== Соңғы 1 сағаттағы қателер (ERROR/WARNING) ====="
docker compose logs --since 1h app 2>/dev/null | grep -E "ERROR|WARNING" | tail -n 10 \
    || echo "Қате табылмады"

echo; echo "===== Том (volume) ====="
docker volume inspect courier_pgdata -f 'Name={{.Name}} Mount={{.Mountpoint}}' 2>/dev/null

exit ${EXIT:-0}
