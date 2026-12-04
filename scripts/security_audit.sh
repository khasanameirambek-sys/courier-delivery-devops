#!/usr/bin/env bash
# DevSecOps: контейнерленген инфрақұрылымның базалық аудиті
set -uo pipefail
cd "$(dirname "$0")/.."
PASS=0; FAILS=0
ok()  { echo "  [PASS] $*"; PASS=$((PASS + 1)); }
bad() { echo "  [FAIL] $*"; FAILS=$((FAILS + 1)); }

echo "== 1. Құпиялар =="
git check-ignore -q .env && ok ".env .gitignore арқылы жасырылған" || bad ".env gitignore-да жоқ"
if git ls-files | grep -qx ".env"; then bad ".env репозиторийге түскен!"; else ok ".env git индексінде жоқ"; fi
if git grep -nE "(PASSWORD|SECRET|TOKEN)=[^$ ]{6,}" -- ':!.env.example' ':!scripts/*' >/dev/null; then
    bad "Кодта ашық құпия бар болуы мүмкін"
else
    ok "Кодта ашық құпиялар табылмады"
fi

echo "== 2. Non-root іске қосу =="
for c in courier_app courier_db; do
    U=$(docker exec "$c" id -u 2>/dev/null || echo "?")
    if [ "$c" = "courier_db" ]; then
        # postgres образында процесс postgres (uid 70) пайдаланушысымен жұмыс істейді
        PU=$(docker exec "$c" stat -c %U /proc/1 2>/dev/null)
        [ "$PU" = "postgres" ] && ok "$c: процесс postgres атынан" || bad "$c: процесс $PU"
    else
        [ "$U" != "0" ] && ok "$c: UID=$U (root емес)" || bad "$c root ретінде іске қосылған"
    fi
done

echo "== 3. Ашық порттар =="
docker ps --format '{{.Names}}: {{.Ports}}' | grep courier
DBPORTS=$(docker port courier_db 2>/dev/null)
[ -z "$DBPORTS" ] && ok "ДҚ порты хостқа жарияланбаған" || bad "ДҚ порты ашық: $DBPORTS"
echo "  Хосттағы тыңдалатын порттар:"
(ss -tlnp 2>/dev/null || netstat -tln 2>/dev/null) | grep -E ":(8000|5432)\b" | sed 's/^/    /'

echo "== 4. Желілерді оқшаулау =="
INTERNAL=$(docker network inspect courier_backend -f '{{.Internal}}' 2>/dev/null)
[ "$INTERNAL" = "true" ] && ok "courier_backend желісі internal" || bad "backend желісі internal емес"

echo "== 5. Контейнер параметрлері =="
RO=$(docker inspect courier_app -f '{{.HostConfig.ReadonlyRootfs}}')
[ "$RO" = "true" ] && ok "app: read-only файл жүйесі" || bad "app: read-only емес"
docker inspect courier_app -f '{{.HostConfig.SecurityOpt}}' | grep -q no-new-privileges \
    && ok "app: no-new-privileges" || bad "app: no-new-privileges жоқ"
MEM=$(docker inspect courier_app -f '{{.HostConfig.Memory}}')
[ "$MEM" -gt 0 ] && ok "app: жад шектеуі $((MEM / 1024 / 1024))MB" || bad "Жад шектелмеген"

echo "== 6. Бейне осалдықтары (Trivy, бар болса) =="
if command -v trivy >/dev/null; then
    trivy image --severity HIGH,CRITICAL --quiet "courier-delivery-api:${APP_VERSION:-1.0.0}" | grep -E "^Total|^courier"
else
    echo "  trivy орнатылмаған — өткізілді"
fi

echo; echo "Нәтиже: PASS=$PASS FAIL=$FAILS"
[ "$FAILS" -eq 0 ]
