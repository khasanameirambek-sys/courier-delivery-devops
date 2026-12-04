#!/usr/bin/env bash
# Логтарды сүзу және талдау
# Қолдану: ./scripts/logs.sh [errors|requests|summary|follow] [уақыт, мыс. 30m]
set -uo pipefail
cd "$(dirname "$0")/.."

MODE=${1:-summary}
SINCE=${2:-1h}

case "$MODE" in
  errors)
    echo "== ERROR/WARNING ($SINCE) =="
    docker compose logs --since "$SINCE" --no-color app | grep -E "ERROR|WARNING|Traceback"
    ;;
  requests)
    echo "== HTTP сұраулар ($SINCE) =="
    docker compose logs --since "$SINCE" --no-color app | grep "courier.http"
    ;;
  follow)
    docker compose logs -f --tail=20 app
    ;;
  summary|*)
    LOGS=$(docker compose logs --since "$SINCE" --no-color app)
    echo "== Логтар қорытындысы ($SINCE) =="
    echo "Барлық жолдар:   $(echo "$LOGS" | wc -l)"
    echo "INFO:            $(echo "$LOGS" | grep -c ' INFO ')"
    echo "WARNING:         $(echo "$LOGS" | grep -c ' WARNING ')"
    echo "ERROR:           $(echo "$LOGS" | grep -c ' ERROR ')"
    echo
    echo "HTTP жауап кодтары бойынша:"
    echo "$LOGS" | grep -oE -- "-> [0-9]{3}" | sort | uniq -c | sort -rn
    echo
    echo "Ең жиі сұралатын жолдар:"
    echo "$LOGS" | grep "courier.http" | awk '{print $(NF-5), $(NF-4)}' | sort | uniq -c \
        | sort -rn | head -5
    ;;
esac
