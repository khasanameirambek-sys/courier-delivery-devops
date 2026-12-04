# Курьерлік жеткізу қызметінің ақпараттық жүйесі

**СӨЖ №15 · «DevOps қолданбалы аспектілері» · Нұсқа 17**
Орындаған: Мейрамбек Х.Б., Сәтбаев университеті

Тапсырыстарды тіркеу, курьерлерді тағайындау және жеткізу күйін бақылауға арналған REST API.
Жоба DevOps циклінің барлық кезеңдерін қамтиды: Git, Docker, Docker Compose, GitHub Actions CI/CD,
Bash-автоматтандыру, мониторинг (`/health`, `/metrics`, `docker stats`), резервтік көшіру және DevSecOps аудиті.

## Архитектура

```mermaid
flowchart LR
    U[Клиент / curl / браузер] -->|HTTP :8000| APP
    subgraph frontend [courier_frontend желісі]
        APP[courier_app<br/>Flask + Gunicorn<br/>user: appuser]
    end
    subgraph backend [courier_backend — internal]
        DB[(courier_db<br/>PostgreSQL 16)]
    end
    APP -->|5432| DB
    DB --- V[(courier_pgdata volume)]
    GH[GitHub Actions] -.->|lint, test, build, smoke| APP
    B[backup.sh] -.->|pg_dump| DB
```

## Тапсырыс мәртебелері

`created → assigned → picked_up → in_transit → delivered`
`created / assigned → cancelled`, `in_transit → failed → assigned` (қайта жеткізу)

Рұқсат етілмеген өту `409 Conflict` қайтарады. Бір курьерде 3-тен артық белсенді тапсырыс болмайды.

## API

| Әдіс | Жол | Сипаттама |
|---|---|---|
| GET | `/health` | Қосымша мен ДҚ күйі (200 / 503) |
| GET | `/metrics` | Prometheus пішіміндегі метрикалар |
| GET/POST | `/api/couriers` | Курьерлер тізімі / жаңа курьер |
| GET/POST | `/api/orders` | Тапсырыстар (`?status=` сүзгісі) / жаңа тапсырыс |
| GET | `/api/orders/<id>` | Бір тапсырыс |
| POST | `/api/orders/<id>/assign` | Курьер тағайындау `{"courier_id": 1}` |
| PATCH | `/api/orders/<id>/status` | Мәртебені өзгерту `{"status": "picked_up"}` |
| GET | `/api/orders/<id>/history` | Мәртебелер тарихы |
| GET | `/api/stats` | Статистика |

## Жылдам іске қосу

```bash
git clone https://github.com/<username>/courier-delivery-devops.git
cd courier-delivery-devops
cp .env.example .env          # POSTGRES_PASSWORD өзгертіңіз
./scripts/deploy.sh
curl http://localhost:8000/health
```

## Скрипттер

| Скрипт | Мақсаты |
|---|---|
| `scripts/deploy.sh` | Тексеру → бэкап → build → up → health күту |
| `scripts/status.sh` | `docker compose ps`, healthcheck, `docker stats`, қателер |
| `scripts/logs.sh [errors\|requests\|summary\|follow] [1h]` | Логтарды сүзу және талдау |
| `scripts/backup.sh` | `pg_dump` → `backups/*.sql.gz`, 7 көшірме ротациясы |
| `scripts/restore.sh <файл\|latest>` | Дамптан қалпына келтіру |
| `scripts/crash_test.sh` | ДҚ апатын модельдеу және қалпына келуін тексеру |
| `scripts/security_audit.sh` | .env, non-root, порттар, желілер аудиті |

## Тесттер (жергілікті)

```bash
pip install -r requirements-dev.txt
flake8 app tests
pytest -v
```
Репозиторий: https://github.com/khasanameirambek-sys/courier-delivery-devops
Тесттер SQLite қолданады, сондықтан PostgreSQL қажет емес.

## Git тармақталуы

`main` — тұрақты тармақ; `feature/*` — жаңа мүмкіндіктер, PR арқылы `main`-ға біріктіріледі (CI міндетті өтуі керек).
