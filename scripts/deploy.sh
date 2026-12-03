#!/usr/bin/env bash
# Қосымшаны орналастыру: тексеру -> бэкап -> құрастыру -> іске қосу -> health
set -euo pipefail

cd "$(dirname "$0")/.."
LOG_FILE="logs/deploy_$(date +%Y%m%d_%H%M%S).log"
mkdir -p logs
exec > >(tee -a "$LOG_FILE") 2>&1

info() { echo -e "\033[1;34m[INFO]\033[0m $*"; }
ok()   { echo -e "\033[1;32m[ OK ]\033[0m $*"; }
fail() { echo -e "\033[1;31m[FAIL]\033[0m $*"; exit 1; }

info "1/6 Алдын ала тексерулер"
command -v docker >/dev/null || fail "Docker орнатылмаған"
docker compose version >/dev/null || fail "Docker Compose v2 жоқ"
[ -f .env ] || fail ".env жоқ. Орындаңыз: cp .env.example .env"
grep -q "change_me" .env && fail ".env ішіндегі әдепкі құпия сөзді өзгертіңіз"
ok "Орта дайын"

info "2/6 Ағымдағы ДҚ-ның бэкабы (егер іске қосулы болса)"
if docker compose ps --status running --services 2>/dev/null | grep -q '^db$'; then
    ./scripts/backup.sh || info "Бэкап жасалмады, жалғастырамыз"
else
    info "ДҚ іске қосылмаған — бэкап өткізілді"
fi

info "3/6 Docker бейнесін құрастыру"
docker compose build --pull app
ok "Бейне құрастырылды"

info "4/6 Сервистерді іске қосу"
docker compose up -d --remove-orphans
ok "Контейнерлер іске қосылды"

info "5/6 /health күту (60 с дейін)"
PORT=$(grep -E '^APP_PORT=' .env | cut -d= -f2); PORT=${PORT:-8000}
for i in $(seq 1 20); do
    if curl -fsS --max-time 3 "http://localhost:${PORT}/health" >/dev/null; then
        ok "Қосымша жауап береді: http://localhost:${PORT}"
        break
    fi
    [ "$i" -eq 20 ] && { docker compose logs --tail=50 app; fail "Health check өтпеді"; }
    sleep 3
done

info "6/6 Ескі бейнелерді тазалау"
docker image prune -f >/dev/null
docker compose ps
ok "Орналастыру аяқталды. Лог: $LOG_FILE"
