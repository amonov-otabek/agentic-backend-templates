# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for agents — the gates reject violations. This is the **proposed,
locked foundation** for an empty project; build into this shape, do not invent
alternatives.

## Stack

| Layer                 | Technology                                              | Role               |
| --------------------- | ------------------------------------------------------- | ------------------ |
| Runtime               | Python 3.12 (`python:3.12-slim`)                        | server runtime     |
| Language              | Python 3.12 — type hints everywhere, `mypy`-clean       | all source         |
| Web framework         | Django 5 + Django REST Framework                        | HTTP API           |
| Database              | PostgreSQL 16 via Django ORM (`psycopg[binary]`)        | persistence        |
| Migrations            | Django migrations (`manage.py makemigrations/migrate`), forward-only | schema |
| Cache / sessions      | Redis 7 via `django-redis`                              | cache, throttle store, ephemeral state |
| Events                | Kafka 3.9 via `confluent-kafka` + transactional outbox  | async domain events |
| Job queue             | Celery 5 + Redis broker; Celery beat for schedules      | background work    |
| Validation            | DRF serializers (`django.core.exceptions` + serializer validators) | input validation |
| Settings validation   | `django-environ` + an explicit startup check            | env validation     |
| Auth                  | `djangorestframework-simplejwt` (access+refresh), `argon2`/`bcrypt` hasher, `pyotp` (2FA) | identity |
| Logging               | stdlib `logging` + `structlog` (JSON in prod)           | structured logs |
| API docs              | `drf-spectacular` (`/api/schema`, `/api/docs`)          | OpenAPI / Swagger UI |
| Integrations          | Stripe, Cloudinary/S3, SMTP (`django.core.mail`), Twilio (SMS), Telegram | providers |
| Testing               | `pytest` + `pytest-django`, `factory_boy`, `pytest-cov` (target 80%+) | tests |
| Quality               | `ruff` (lint) + `black` (format) + `mypy`, `pre-commit` | lint/format/hooks |
| Serving               | `gunicorn` with `uvicorn` workers (ASGI)                | production server |

Package/dependency manager: **`uv`** is canonical (`pyproject.toml` + `uv.lock`);
`requirements.txt` may be exported for Docker but the lockfile is the source of truth.
Do not maintain two lockfiles.

## Commands

| Action | Command |
| --- | --- |
| Dev server | `python manage.py runserver` |
| Lint | `ruff check .` |
| Format check | `black --check .` |
| Typecheck (native gate) | `mypy .` |
| Tests | `pytest` |
| Coverage | `pytest --cov --cov-report=term-missing` |
| Make migrations | `python manage.py makemigrations` |
| Migrate | `python manage.py migrate` |
| Seed | `python manage.py seed` (custom management command) |
| Celery worker | `celery -A config worker -l info` |
| Celery beat | `celery -A config beat -l info` |
| Start (prod) | `gunicorn config.asgi:application -k uvicorn.workers.UvicornWorker` |
| Full dev stack (app + infra) | `docker compose -f docker/compose/docker-compose.dev.yml up` |
| Infra only (no app) | `docker compose -f docker/compose/docker-compose.images.yml up` |

Build, `/review` and `/solve` run exactly these — keep them accurate.

## Folder structure

The Django project package is `config/`; each domain is its own Django app under
`apps/`. Imports are absolute from the `apps` namespace (`apps.identity.services`),
never deep relative chains.

```
config/                       ← Django project package
├── settings/                 ← base.py, dev.py, prod.py, test.py (split settings)
├── urls.py                   ← root URLConf; includes apps under /api/v1
├── asgi.py / wsgi.py         ← entrypoints (ASGI canonical)
└── celery.py                 ← Celery app + autodiscover_tasks
apps/
├── core/                     ← shared building blocks (no domain logic)
│   ├── renderers.py          ← EnvelopeJSONRenderer (success envelope)
│   ├── exceptions.py         ← custom_exception_handler (error envelope) + AppError
│   ├── pagination.py         ← EnvelopePageNumberPagination
│   ├── permissions.py        ← role/permission DRF permission classes
│   ├── models.py             ← TimeStampedModel, SoftDeleteModel, UUID PK base
│   ├── middleware.py         ← request-id, request logging
│   ├── responses.py          ← envelope helpers
│   └── health/               ← liveness/readiness views
├── events/                   ← event service, topics, publishers/, subscribers/
├── outbox/                   ← outbox model, outbox_repository, outbox_sweeper task
└── <domain>/                 ← one app per domain module (see App shape)
test/                          ← mirrors config/ + apps/ (see Test structure)
manage.py
Dockerfile                    ← multi-stage: development / builder / production
docker/
├── compose/                  ← docker-compose.{dev,images,staging,production}.yml
├── environments/             ← postgres.env, redis.env, kafka.env
└── images/                   ← postgres/, redis/, kafka/, nginx/ (Dockerfile + conf each)
```

### App shape (every `apps/<domain>/`)

```
apps.py            ← AppConfig (ready() wires signals/subscribers)
urls.py            ← DRF router / urlpatterns; self-contained, included by config/urls.py
views.py           ← thin: parse → validate (serializer) → call service → return Response
serializers.py     ← DRF serializers: input validation + output shaping (no DB rows leaked)
services.py        ← business logic (module-level functions); orchestrates repos/tasks
repositories.py    ← all ORM access (querysets/managers); encapsulated here only
models.py          ← Django models (schema source of truth)
tasks.py           ← Celery tasks (optional)
subscribers.py     ← Kafka event consumers (optional)
migrations/        ← Django migrations, forward-only
```

Every file an agent creates must fit this tree; test files follow
**Test structure** below. New top-level packages require
developer approval first.

## Test structure (HARD)

Every project built from this template uses this exact test layout. Gate 4 fails any change whose test files break any rule below.

```
test/
├── __init__.py                ← every test folder has one (no module-name clashes)
├── main_spec.py               ← lifecycle: settings load, ASGI/WSGI app boot
├── app_spec.py                ← HTTP: root URLs, envelope renderer, exception handler
├── setup.py                   ← self-contained env + global fixtures (pytest plugin)
├── helpers.py                 ← factories, builders, mocks (no assertions)
├── config/                    ← mirrors config/: urls_spec.py, celery_spec.py, settings/
├── apps/core/                 ← renderers_spec.py, exceptions_spec.py, permissions_spec.py, …
├── apps/events/  apps/outbox/ ← mirror apps/events, apps/outbox
├── apps/<domain>/             ← services_spec.py, repositories_spec.py, views_spec.py, …
└── e2e/                       ← app_e2e_spec.py, <domain>_e2e_spec.py
```

Source → spec mapping:

```
config/asgi.py                      → test/main_spec.py (lifecycle)
config/urls.py                      → test/config/urls_spec.py
apps/identity/services.py           → test/apps/identity/services_spec.py
apps/core/exceptions.py             → test/apps/core/exceptions_spec.py
```

1. **One location only.** Every test file lives under `test/` at the project root — never next to a source file, never inside a module/feature folder, never in a second test folder.
2. **Fixed root files — nothing else at the root.** `main_spec.py` covers lifecycle only: settings load, ASGI/WSGI application boot. `app_spec.py` covers HTTP-level behavior only: root API, health, response envelope, global exception handlers, not-found. `setup.py` makes the suite self-contained: test env defaults (32-char secrets, test DB/Redis URLs) and `DJANGO_SETTINGS_MODULE=config.settings.test`, set before Django loads, global fixtures and provider mocks. It is loaded as a pytest plugin (`-p test.setup`), so no `conftest.py` and no developer `.env` file are needed. `helpers.py` holds factory_boy factories, builders and mocks — no assertions, no fixtures. Besides these four (and `__init__.py`), the root holds only mirrored folders and `e2e/`.
3. **Mirror the source tree.** Every other spec sits at the path of the file it tests: same folder names, same file name, plus the `_spec.py` suffix (`auth_service.py` → `auth_service_spec.py`; `test_*.py` is not used).
4. **One spec per source file.** Moving or renaming a source file moves or renames its spec in the same change.
5. **No catch-all spec.** Logic shared across the app is tested at the mirrored path of the file that owns it — never in a "global" / "misc" / "utils" spec.
6. **Specs import only source code and the helpers file** — never another spec, never a fixture defined inside another spec.
7. **End-to-end tests** live only in `test/e2e/`, named `<area>_e2e_spec.py`. Unit/integration specs never go there; the e2e folder may hold one `helpers` file of its own (route/bridge mocks, launch fixtures).
8. **pytest discovery is configured, not assumed.** `pyproject.toml` `[tool.pytest.ini_options]` must contain `testpaths = ["test"]`, `python_files = ["*_spec.py"]`, `pythonpath = ["."]` and `addopts = "-p test.setup"`. Without `python_files`, pytest silently collects **zero** specs — a green run with 0 tests is a gate failure, not a pass. Inside a spec, test functions still start with `test_` and classes with `Test` (pytest defaults).
9. **Runner config follows the folder.** Unit run: `pytest --ignore=test/e2e`; e2e: `pytest test/e2e`. Coverage measures `apps/` and `config/`. If the config disagrees with this section, fix the config in the same change.
10. **Same tree in every template.** The root file names (`main`, `app`, `setup`, `helpers`, `e2e/`) are identical across all stacks, so a developer moving between a TS and a Python API finds the same layout. A change to this rule is applied to every template at once.
11. **Legacy layout is drift, not precedent.** If existing code or a feature spec places tests elsewhere (e.g. a module's own `tests/` folder or `*.test.ts` files), new and modified tests still follow this section; moving the old ones is its own change — surface the drift to the developer, never silently mass-move files.

## Boundary rules (HARD)

1. Views stay thin — parse, validate via serializer, delegate to a service, return a
   `Response`. No business logic, no ORM queries in views.
2. Business logic lives in `services.py`; **all ORM access lives in `repositories.py`**
   (querysets/managers). No `.objects.` queries in views or serializers.
3. No raw model instances or `__dict__` returned to the client — shape output through a
   serializer and the response envelope.
4. Apps do not import each other's services/repositories directly — cross-app
   communication goes through Kafka events or shared `apps.core` providers.
5. App `urls.py` is self-contained and included by `config/urls.py` under `/api/v1`.
6. Never mutate shared structures in place — prefer new objects; use `update_fields`
   for narrow writes.
7. Multi-write operations run inside `transaction.atomic()`.

## Cross-cutting invariants

- **Settings validated at startup** via `django-environ`; missing/invalid required
  settings → raise `ImproperlyConfigured` (process refuses to boot).
- **Secrets ≥ 32 chars** (`SECRET_KEY`, JWT signing key) — enforced by the startup check.
- **Migrations** Django-managed, forward-only, reversible where possible; `UUIDField`
  PKs; `DateTimeField` (tz-aware) timestamps; soft deletes via `deleted_at`.
- **Graceful shutdown** — gunicorn drains workers; Celery uses warm shutdown; DB and
  Redis pools close cleanly.
- **Health endpoints**: `/health` + `/health/live` (liveness), `/health/ready`
  (readiness probes Postgres/Redis/Kafka, returns 503 if any is down).
- **Response envelope** (`apps/core/renderers.py` + `exceptions.py`):
  - success: `{ success: true, data, meta? }`
  - error: `{ success: false, error: { code, message, fields? } }`
  - paginated: `data` is the items array, `meta: { page, limit, total, totalPages }`
- All user-facing strings go through Django i18n (`gettext` / `gettext_lazy`).
- **Docker networking** — two dev modes: (a) the full-stack dev compose
  (`docker-compose.dev.yml`) runs the app + Postgres + Redis + Kafka + RabbitMQ;
  (b) the infra-only compose (`docker-compose.images.yml`) runs just infra while the
  app runs on the host (`uv run python manage.py runserver`). All containers join one
  shared named Docker network. Inside Docker, the app reaches infra by **Compose
  service name as host — never `localhost`** (e.g. `DATABASE_URL=postgresql://…@postgres:5432/<db>`,
  `REDIS_URL=redis://redis:6379`, Kafka `kafka:9092` internal listener,
  Celery/RabbitMQ `amqp://rabbitmq:5672`). On the host against infra-only Docker, use
  `localhost` + the published ports. `.env.example` documents both forms.

## Decisions log

Locked decisions agents must not re-litigate.

- **DRF over plain Django views** — serializers, throttling, content negotiation, and
  a uniform auth/permission layer come for free; all endpoints are DRF.
- **Django ORM + Django migrations over raw SQL** — the ORM is the schema source of
  truth; migrations are generated and forward-only (this is the deliberate divergence
  from the raw-SQL sibling templates).
- **Celery for async, not in-request work** — anything slow or external (email, SMS,
  reconciliation) is a Celery task; views stay fast.
- **Transactional outbox for events** — publishers write domain events into the outbox
  table inside the caller's `transaction.atomic()`; a Celery beat sweeper publishes to
  Kafka, so events commit atomically with state changes.
- **Modular monolith** — one Django project, domain apps isolated by app boundary +
  event boundaries (not separate services).
- **Compose service names over `localhost` inside Docker** — containers address infra by
  service name on the shared network (`postgres`, `redis`, `kafka`, `rabbitmq`); `localhost`
  is reserved for the host-app + infra-only mode, so the same `.env.example` documents both.
