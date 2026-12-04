#!/usr/bin/env bash
# Апатты модельдеу: ДҚ сервисін тоқтатып, мониторинг реакциясын тексеру
set -uo pipefail
cd "$(dirname "$0")/.."
PORT=$(grep -E '^APP_PORT=' .env | cut -d= -f2); PORT=${PORT:-8000}

check() { curl -s -o /dev/null -w "%{http_code}" --max-time 3 "http://localhost:${PORT}/health"; }

echo "1) Қалыпты күй: /health -> $(check)"
echo "2) ДҚ контейнерін тоқтатамыз (апат)"
docker compose stop db
sleep 3
echo "   /health -> $(check)  (күтілетін: 503)"
curl -s "http://localhost:${PORT}/health"; echo
echo "   Қосымша логындағы қате:"
docker compose logs --since 1m app | grep -E "ERROR" | tail -n 3

echo "3) ДҚ-ны қалпына келтіреміз"
docker compose start db
for i in $(seq 1 15); do
    [ "$(check)" = "200" ] && { echo "   /health -> 200, жүйе $((i * 2)) с ішінде қалпына келді"; exit 0; }
    sleep 2
done
echo "   Жүйе қалпына келмеді!"; exit 1
