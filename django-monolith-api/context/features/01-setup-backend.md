# Feature 01 — Backend Setup & Scaffold

- Feature ID: FEAT-01
- Status: todo
- Depends on: none (this is the foundation — every other feature depends on it)
- App: `django-monolith-api`

> TO BUILD — this project is empty (no code yet). This spec describes the
> planned Django 5 + DRF modular-monolith foundation to stand up first.
> No feature module may start until this feature is complete.

## Goal

Stand up the backend as a runnable **Django 5 + Django REST Framework**
modular monolith: scaffold the `config/` project package and `apps/` domain
layout, wire PostgreSQL (Django ORM), Redis, Kafka, and Celery, expose the
shared response envelope + health endpoints, and prove the app boots clean
with `runserver` + `migrate` green. This is built before identity.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `config/` project package with split settings (`base/dev/prod/test`); `DJANGO_SETTINGS_MODULE` selects environment.
- [ ] `apps/core/` provides `EnvelopeJSONRenderer`, `custom_exception_handler` + `AppError`, `EnvelopePageNumberPagination`, permission classes, base models, middleware, and `responses.py`.
- [ ] `apps/events/` + `apps/outbox/` packages exist with the event service, topic map, outbox model/repository, and the `outbox_sweeper` Celery beat task.
- [ ] `uv sync` (or `uv pip install`) installs all dependencies; `uv.lock` is the single source of truth.
- [ ] `.env.local` created from `.env.example` with all canonical keys; secrets ≥ 32 chars; `.env.local` is gitignored.
- [ ] Startup settings check raises `ImproperlyConfigured` and refuses to boot on any missing required key or a secret shorter than 32 chars.
- [ ] `python manage.py migrate` applies all migrations clean against a local Postgres (incl. `outbox` + `processed_events`).
- [ ] DB, Redis, and Celery clients connect on boot with no errors.
- [ ] `python manage.py runserver` boots; `GET /health` and `GET /health/live` return 200; `GET /health/ready` returns 200 when infra is up and 503 when a dependency is down.
- [ ] Every response is wrapped by the envelope renderer (success `{success,data,meta?}`) and the exception handler (error `{success,error:{code,message,fields?}}`).
- [ ] `drf-spectacular` serves `/api/schema` and Swagger UI at `/api/docs`.
- [ ] Default-deny is in effect (`DEFAULT_PERMISSION_CLASSES = [IsAuthenticated]`); health/docs endpoints are `AllowAny`.
- [ ] Docker Compose dev + infra-only stacks bring up Postgres + Redis + Kafka locally.
- [ ] All containers join one shared named Docker network; the in-Docker app addresses infra by Compose service name (`postgres`/`redis`/`kafka`/`rabbitmq`), and the host-app + infra-only mode uses `localhost` + published ports — both forms documented in `.env.example`.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Contract

### Database tables

No domain tables yet. This feature creates only the framework-managed and
shared infrastructure tables via Django migrations:

- `outbox` — id (UUID), event_name, aggregate, payload (JSONField), status, created_at, published_at (written inside the caller's `transaction.atomic()`; swept to Kafka).
- `processed_events` — id, event_id (unique), consumer, processed_at (consumer idempotency dedupe).
- Django built-in tables (`auth_*`, `django_migrations`, `django_content_type`, etc.) created by `migrate`.

### Events

- Emitted: none yet (the event service + outbox plumbing are wired here; domain events are added by their owning apps).
- Consumed: none yet (subscriber registration hooks exist; consumers are added by their owning apps).

## Notes

### Stack (locked — see `context/architecture.md`)

| Layer            | Choice                                                                 |
| ---------------- | --------------------------------------------------------------------- |
| Runtime          | Python 3.12 (`python:3.12-slim`)                                       |
| Framework        | Django 5 + Django REST Framework                                       |
| Database         | PostgreSQL 16 via Django ORM (`psycopg[binary]`)                       |
| Migrations       | Django migrations (`makemigrations`/`migrate`), forward-only          |
| Cache / sessions | Redis 7 via `django-redis` (cache, throttle store, ephemeral state)   |
| Events           | Kafka 3.9 (`confluent-kafka`) + transactional outbox                  |
| Job queue        | Celery 5 + Redis broker; Celery beat for schedules                    |
| Auth             | `djangorestframework-simplejwt`, Argon2/bcrypt hasher, `pyotp` (2FA)  |
| Validation       | DRF serializers; settings via `django-environ` + startup check        |
| API docs         | `drf-spectacular` (`/api/schema`, `/api/docs`)                        |
| Logging          | stdlib `logging` + `structlog` (JSON in prod)                         |
| Serving          | `gunicorn` + `uvicorn` workers (ASGI)                                 |
| Tooling          | `uv`, `ruff`, `black`, `mypy`, `pre-commit`, `pytest`/`pytest-django` |

### Folder structure (HARD CONTRACT — see `context/architecture.md`)

```
config/                       ← Django project package
├── settings/                 ← base.py, dev.py, prod.py, test.py (split settings)
├── urls.py                   ← root URLConf; includes apps under /api/v1
├── asgi.py / wsgi.py         ← entrypoints (ASGI canonical)
└── celery.py                 ← Celery app + autodiscover_tasks
apps/
├── core/                     ← renderers, exceptions, pagination, permissions,
│                               models (TimeStamped/SoftDelete/UUID PK), middleware,
│                               responses helpers, health/ views
├── events/                   ← event service, topics, publishers/, subscribers/
├── outbox/                   ← outbox model, repository, outbox_sweeper Celery task
└── <domain>/                 ← one app per domain (identity, analytics, audit,
                                payment, notification, message)
manage.py
Dockerfile                    ← multi-stage: development / builder / production
docker/                       ← compose/ · environments/ · images/ (postgres, redis, kafka, nginx)
scripts/                      ← deploy.sh · health.sh
```

#### App shape (every `apps/<domain>/`)

`apps.py` (AppConfig, `ready()` wires signals/subscribers) · `urls.py` (DRF
router, included by `config/urls.py`) · `views.py` (thin) · `serializers.py`
· `services.py` · `repositories.py` (all ORM access) · `models.py` ·
`tasks.py` (Celery, optional) · `subscribers.py` (Kafka, optional) ·
`migrations/`. Tests do not live in the app — they go in root
`test/apps/<domain>/` (see `context/architecture.md` → Test structure).

### Scope

#### Project scaffold
- `config/` project package with split settings (`base/dev/prod/test`); `DJANGO_SETTINGS_MODULE` selects per environment.
- `apps/core/` shared building blocks: `EnvelopeJSONRenderer`, `custom_exception_handler` + `AppError`, `EnvelopePageNumberPagination`, role/permission DRF permission classes, base models (`TimeStampedModel`, `SoftDeleteModel`, UUID PK base), request-id + request-logging middleware, `responses.py` helpers.
- `apps/events/` and `apps/outbox/` packages with the event service, topic map, outbox model + repository, and the `outbox_sweeper` Celery beat task (publishers/subscribers filled by owning apps later).
- Empty per-domain app packages registered in `INSTALLED_APPS` so later features land in a known shape.

#### Settings & environment
- `django-environ` reads `.env.local` then `.env` (real process env wins); an explicit startup check raises `ImproperlyConfigured` on any missing/invalid required setting (process refuses to boot).
- `SECRET_KEY` and the JWT signing key must be **≥ 32 chars** — enforced by the startup check.
- `.env.example` mirrors every canonical key with empty/placeholder values (committed); `.env.local` holds real secrets (gitignored, never committed).

#### Infra wiring
- PostgreSQL via Django ORM (`DATABASES` from `DATABASE_URL`); connection pool / health on boot.
- Redis via `django-redis` for cache + DRF throttle store + ephemeral state.
- Celery app in `config/celery.py` (`autodiscover_tasks`); Redis broker; Celery beat schedule includes the outbox sweeper.
- Kafka producer/consumer config in `apps/events/`; topics grouped by aggregate in `apps/events/topics.py` with a catch-all `app.events`.
- **Docker networking**: two dev modes — (a) full-stack dev compose (`docker-compose.dev.yml`) runs the app + Postgres + Redis + Kafka + RabbitMQ; (b) infra-only compose (`docker-compose.images.yml`) runs just infra while the app runs on the host (`uv run python manage.py runserver`). All containers join one shared named Docker network (declared in the compose file, every service attached). Inside Docker the app reaches infra by **Compose service name as host — never `localhost`** (`@postgres:5432`, `redis:6379`, Kafka `kafka:9092` internal listener, RabbitMQ `amqp://rabbitmq:5672`); the host-app mode uses `localhost` + published ports. `.env.example` documents both forms.

#### DRF surface & ops
- `DEFAULT_PERMISSION_CLASSES = [IsAuthenticated]` (default-deny); public endpoints opt out with `[AllowAny]`.
- `EnvelopeJSONRenderer` + `custom_exception_handler` produce the success/error envelope for every response (no response escapes the envelope).
- `drf-spectacular` serves `/api/schema` and Swagger UI at `/api/docs`.
- Health endpoints: `/health` + `/health/live` (liveness) and `/health/ready` (readiness probes Postgres/Redis/Kafka; 503 if any is down).
- Docker Compose dev + infra-only stacks; multi-stage Dockerfile.

#### Out of scope
- Any domain model logic (identity, payment, etc.) — those are later features.
- Production infra provisioning beyond the provided Docker Compose stacks.

### Notes

#### Environment variables (canonical keys)

Authoritative env KEYS. Non-secret defaults shown; **secret values live only
in `.env.local` (gitignored)**. `.env.example` mirrors these keys with
empty/placeholder values.

```
# App
DJANGO_SETTINGS_MODULE=config.settings.dev
DEBUG=False
SECRET_KEY=<secret ≥32 chars → .env.local>
ALLOWED_HOSTS=localhost,127.0.0.1
LOG_LEVEL=info

# Database
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres

# Redis (cache + Celery broker/result + throttle store)
REDIS_URL=redis://:redis@localhost:6379/0
CELERY_BROKER_URL=redis://:redis@localhost:6379/1
CELERY_RESULT_BACKEND=redis://:redis@localhost:6379/2

# Kafka
KAFKA_BOOTSTRAP_SERVERS=localhost:9094
KAFKA_CONSUMER_GROUP=django-app

# JWT (simplejwt; lifetimes in minutes/days)
JWT_SIGNING_KEY=<secret ≥32 chars → .env.local>
ACCESS_TOKEN_LIFETIME_MIN=15
REFRESH_TOKEN_LIFETIME_DAYS=7

# CORS
CORS_ALLOWED_ORIGINS=http://localhost:3000

# URLs
APP_URL=http://localhost:3000
API_URL=http://localhost:8000
```

#### Tasks (optional)

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
