# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for Builders — QA rejects violations. This is the **proposed,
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

QA and Builders run exactly these — keep them accurate.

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
tests/             ← pytest tests
```

Every file a Builder creates must fit this tree. New top-level packages require
developer approval first.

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
