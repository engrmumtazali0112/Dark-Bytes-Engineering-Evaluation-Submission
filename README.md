# Dark Bytes — Engineering Evaluation Submission

A runnable Django project demonstrating the fixes and reasoning behind all four
assessment scenarios. Written answers are in `evaluation/answers.md`; the
actual bug fix and its regression tests live in `chat/services.py`,
`chat/tasks.py`, `chat/cache_utils.py`, and `chat/tests/`.

## Project Structure

```
darkbytes_assessment/
├── manage.py
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── README.md
├── darkbytes/              # Django project package
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── celery.py
├── chat/                   # Core app
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── services.py         # MessageService, PerformanceMonitor, NotificationService
│   ├── tasks.py             # Celery tasks w/ retry logic
│   ├── cache_utils.py       # Order-independent cache key helper (Scenario 2 fix)
│   └── tests/
│       ├── test_scenario1.py
│       ├── test_scenario2.py
│       ├── test_scenario3.py
│       └── test_scenario4.py
├── scripts/
│   ├── debug_performance.py
│   ├── load_test.py
│   └── monitoring.py
└── evaluation/
    └── answers.md           # Short-form written answers
```

## Running Locally (Docker — recommended)

```bash
cp .env.example .env
docker-compose up --build
```

This starts Postgres, Redis, the Django dev server (`web`, port 8000), a Celery
worker, and Celery beat. Migrations run automatically before the dev server starts.

## Running Locally (without Docker)

Requires a local Postgres and Redis instance.

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # adjust DB_HOST/REDIS_URL if not using Docker
python manage.py migrate
python manage.py runserver
```

In separate terminals:
```bash
celery -A darkbytes worker --loglevel=info
celery -A darkbytes beat --loglevel=info
```

## Running the Tests

```bash
python manage.py test chat
```

Covers all four scenarios:
- `test_scenario1.py` — confirms `select_related` prevents N+1 queries and DB is correctly identified as the bottleneck.
- `test_scenario2.py` — regression tests for the fixed cache-key bug, atomicity, and failure handling.
- `test_scenario3.py` — encodes the scaling-priority decision as an assertable leverage model.
- `test_scenario4.py` — encodes the risk ranking as an explicit, checkable ordering.

## API Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/messages/` | Send a message |
| GET | `/api/messages/<user1_id>/<user2_id>/` | Fetch message history |
| GET | `/api/messages/<user1_id>/<user2_id>/preview/` | Cached last-message preview |
| GET | `/api/performance/` | DB/cache/Redis health (Scenario 1 debugging) |
| POST | `/api/simulate_production_issue/` | Local-only load simulation |

## Debugging & Load Testing Scripts

```bash
python scripts/debug_performance.py     # one-shot DB/index/cache health dump
python scripts/monitoring.py            # polling monitor while under load
locust -f scripts/load_test.py --host=http://localhost:8000
```

## Notes

- `django-debug-toolbar` is enabled only when `DEBUG=True`.
- `pg_stat_statements` must be enabled on Postgres for `PerformanceMonitor.check_db_performance()` to return rows; the method fails safe (returns `[]`) otherwise.
- The Scenario 2 fix is the one piece of this repo worth reading closely: `chat/cache_utils.py` + the `transaction.on_commit()` usage in `chat/services.py`.
