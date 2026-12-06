# Feature 01 — Backend Setup & Scaffold

- Feature ID: FEAT-01
- Status: todo
- Depends on: none (this is the foundation — every other feature depends on it)
- App: `fastapi-monolith-api`

> This project is EMPTY. This spec describes the FastAPI application to BUILD
> from scratch: the ASGI app, the per-domain module layout, settings, the
> database/cache/event/queue wiring, health endpoints, the response envelope,
> and a clean `uvicorn` boot. No feature module may start until this is done.

## Goal

Stand up a runnable FastAPI + Python modular-monolith API: bootstrap the ASGI
app with a lifespan that connects PostgreSQL (async SQLAlchemy 2.0 + asyncpg),
Redis, Kafka, and RabbitMQ; load and validate settings via pydantic-settings;
wire Alembic migrations; expose health endpoints and OpenAPI docs; and prove the
app boots clean with `uvicorn` and no runtime errors.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `app/` matches the folder-structure contract; absolute imports rooted at `app`.
- [ ] `uv sync` installs deps from a single lockfile (no mixing `uv.lock` with `requirements*.txt`).
- [ ] `.env.example` lists all canonical keys with placeholder values (documenting both the in-Docker service-name form, e.g. `@postgres:5432`, and the host `localhost` + published-port form); `.env.local` (gitignored) holds real secrets.
- [ ] Compose declares one shared named network and attaches every container; the app reaches infra by Compose service name inside Docker (never `localhost`), and `docker-compose.images.yml` runs infra-only with the app on the host.
- [ ] `settings.py` validates required env at boot; secrets < 32 chars fail fast.
- [ ] `uv run alembic upgrade head` creates the outbox/idempotency tables clean against local Postgres.
- [ ] Lifespan connects Postgres + Redis + Kafka + RabbitMQ on startup and releases them cleanly on shutdown.
- [ ] `uv run uvicorn app.main:app` boots with no runtime errors in the first 5 seconds.
- [ ] `GET /health` → 200; `GET /health/ready` → 200 with all deps up, 503 when one is down.
- [ ] `/docs`, `/redoc`, `/openapi.json` render.
- [ ] Response-envelope models + helpers exist; the error handler returns the error envelope (not FastAPI's default 422 body).
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Contract

### Database tables (this feature owns)

- `domain_events` — id, aggregate, event_name, payload(jsonb), published_at, created_at (outbox)
- `processed_events` — event_id (pk), consumer, processed_at (consumer idempotency)
- `migrations` bookkeeping is owned by Alembic (`alembic_version`).

### Events emitted/consumed

None at the app level — the wiring (producer, sweeper, topic map) is created here;
domain events are added by their owning modules (FEAT-02..07).

## Notes

### Stack (locked — see `context/architecture.md`)

| Layer | Choice |
| --- | --- |
| Runtime / language | Python 3.12, full type hints |
| Web framework | FastAPI (ASGI) |
| ASGI server | uvicorn (dev) / gunicorn + uvicorn workers (prod) |
| Database | PostgreSQL 16 via async SQLAlchemy 2.0 + asyncpg |
| Migrations | Alembic — forward-only, autogenerate-reviewed |
| Cache / ephemeral state | Redis 7 via redis-py async client |
| Events | Kafka via `aiokafka` + transactional outbox |
| Job queue | RabbitMQ via `aio-pika`; Celery (Redis broker) optional |
| Validation / settings | Pydantic v2 + pydantic-settings |
| Auth primitives | `python-jose` (JWT), `passlib[bcrypt]`, `pyotp` (2FA) |
| Logging | `structlog` (JSON in prod, pretty in dev) |
| API docs | FastAPI OpenAPI (`/docs`, `/redoc`, `/openapi.json`) |
| Testing | pytest + pytest-asyncio + httpx (`ASGITransport`) |
| Quality | ruff + black + mypy, pre-commit |
| Packaging | `pyproject.toml`; **uv** canonical (`uv.lock`) |

### Folder structure (HARD CONTRACT — from `context/architecture.md`)

```
app/
├── main.py                 ← create_app() + lifespan (startup/shutdown)
├── configs/                ← settings, database, redis, kafka, rabbitmq, openapi
├── database/               ← database.py, base.py, seed.py, migrations/ (Alembic), alembic.ini
├── events/                 ← event_service, event_topics, publishers/, subscribers/
├── queues/                 ← queue_service, queue_names, worker.py / celery.py
├── modules/<name>/         ← one package per domain module
├── routes/__init__.py      ← APIRouter including every module router under /api/v1
└── shared/                 ← dependencies, middleware, providers, utils, constants,
                              errors, i18n, outbox, cache, schemas, types
Dockerfile                  ← multi-stage: development / builder / production
docker/                     ← compose/, environments/, images/
```

#### Module shape (every `modules/<name>/`)

`__init__.py` · `module.py` (APIRouter aggregator) · `router/` · `service/` ·
`repository/` · `models/` · `schemas/` · `subscribers/` (opt) · `queue/` (opt). Tests do not live in the module — they go
in root `test/modules/<name>/` (see `context/architecture.md` → Test structure).

### Scope

#### App bootstrap & lifespan

- `create_app()` builds the FastAPI instance, mounts middleware (error handler,
  request logger, security headers, CORS), and includes `routes/__init__.py` at `/api/v1`.
- An async lifespan: on startup connect the DB engine, Redis client, Kafka
  producer, and RabbitMQ connection, then start the outbox sweeper; on shutdown
  drain WebSockets, stop the sweeper/consumers, dispose the engine, and close Redis.

#### Settings & secrets

- `configs/settings.py` (pydantic-settings) loads env from `.env.local` then `.env`
  (real process env wins), validates ALL required keys at import/boot, and fails fast on any missing/invalid value.
- JWT access/refresh and session-token secrets must be **≥ 32 chars** (validator-enforced).

#### Database & migrations

- `database/database.py`: async engine + `async_sessionmaker` + a `get_session`
  FastAPI dependency. `database/base.py`: `DeclarativeBase`, metadata, timestamp +
  soft-delete mixins.
- Alembic configured (`alembic.ini` + `migrations/env.py`) for forward-only,
  autogenerate-reviewed revisions; UUID PKs (`gen_random_uuid()`), `TIMESTAMPTZ` columns.
- `database/seed.py` runner stub.

#### Cache / events / queue wiring

- `configs/redis.py` async client; `shared/cache/cache_service.py`.
- `configs/kafka.py` + `events/event_service.py` (aiokafka producer/consumer),
  `events/event_topics.py` (aggregate→topic map, catch-all `app.events`).
- `shared/outbox/` (`outbox_repository`, `outbox_sweeper`) backed by `domain_events`
  and `processed_events` tables.
- `configs/rabbitmq.py` + `queues/queue_service.py` + `queue_names.py` + `worker.py`.

#### Health & docs

- `GET /health` + `GET /health/live` (liveness); `GET /health/ready` probes
  Postgres/Redis/Kafka/RabbitMQ and returns 503 if any dependency is down.
- OpenAPI served at `/docs`, `/redoc`, `/openapi.json` (`configs/openapi.py`).

#### Response envelope & errors

- `shared/schemas/api.py`: `SuccessResponse[T]`, `ErrorResponse`, `ErrorDetail`,
  `PaginationMeta` (Pydantic v2 generics). `shared/utils/response.py` helpers
  (`success`/`created`/`no_content`/`paginated`/`error`).
- `shared/errors/app_error.py`: `AppError` + exception handlers that remap validation
  failures and app errors into the error envelope (`{ code, message, fields? }`),
  i18n-localized by `ErrorCode`.

#### Docker & tooling

- Multi-stage `Dockerfile` (development/builder/production) and `docker/` compose
  + environments + per-service images (postgres, redis, kafka, rabbitmq, nginx).
- Two dev modes on one shared named Docker network: full stack
  (`docker-compose.dev.yml` — app + Postgres/Redis/Kafka/RabbitMQ) and infra-only
  (`docker-compose.images.yml` — infra while the app runs on the host via
  `uv run uvicorn app.main:app --reload`). Inside Docker, services address each other
  by Compose service name (`postgres:5432`, `redis:6379`, `kafka:9092` internal
  listener, `rabbitmq:5672`) — never `localhost`; host-against-infra-only uses
  `localhost` + published ports. `.env.example` documents both forms.
- `pyproject.toml` with ruff/black/mypy/pytest config; pre-commit hooks.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
