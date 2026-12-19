# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for agents — the gates reject violations. This is the **planned
foundation** for an empty project, the canonical FastAPI sibling to the
`typescript-express-monolith-api` reference. Keep it locked.

## Stack

| Layer                 | Technology                                              | Role               |
| --------------------- | ------------------------------------------------------- | ------------------ |
| Runtime               | Python 3.12 (`python:3.12-slim`)                        | server runtime     |
| Language              | Python 3.12 — full type hints, `from __future__` clean  | all source         |
| Web framework         | FastAPI (ASGI)                                          | HTTP API           |
| ASGI server           | uvicorn (dev) / gunicorn + uvicorn workers (prod)       | serving            |
| Database              | PostgreSQL 16 via async SQLAlchemy 2.0 + asyncpg         | persistence        |
| Migrations            | Alembic — forward-only, autogenerate-reviewed revisions  | schema             |
| Cache / sessions      | Redis 7 via `redis` (redis-py async client)             | cache, rate-limit store, ephemeral state |
| Events                | Kafka 3.9 via `aiokafka` + transactional outbox          | async domain events |
| Job queue             | RabbitMQ 4.1 via `aio-pika`; Celery (Redis broker) optional | background work  |
| Realtime              | FastAPI WebSockets (JWT-authed handshake)               | push to clients    |
| Validation            | Pydantic v2 (schemas) + pydantic-settings (env)         | input + env validation |
| Auth                  | JWT access+refresh (`python-jose`), `passlib[bcrypt]`, `pyotp` (2FA) | identity |
| Logging               | `structlog` (JSON in prod, pretty in dev)               | structured logs |
| API docs              | FastAPI built-in OpenAPI (`/docs`, `/redoc`, `/openapi.json`) | docs |
| Integrations          | Stripe, Cloudinary, SMTP (`aiosmtplib`), Twilio (SMS), Telegram, Pillow | providers |
| Testing               | pytest + pytest-asyncio + httpx (`ASGITransport`), Playwright (e2e) | tests |
| Quality               | ruff (lint) + black (format) + mypy, pre-commit hooks   | lint/format/types |
| Packaging             | `pyproject.toml`; uv or pip-tools for locked deps        | dependency mgmt |

Dependency manager: **uv** is canonical (`uv.lock`, `uv sync`, `uv run`). Pick one
lockfile for the new project and do not mix `uv.lock` with `requirements*.txt`.

## Commands

| Action | Command |
| --- | --- |
| Dev server | `uv run uvicorn app.main:app --reload` |
| Lint | `uv run ruff check .` |
| Format check | `uv run black --check .` |
| Typecheck (native gate) | `uv run mypy app` |
| Tests | `uv run pytest` |
| Coverage | `uv run pytest --cov=app --cov-report=term-missing` |
| E2E | `uv run pytest test/e2e` (Playwright) |
| Migrate | `uv run alembic upgrade head` |
| New migration | `uv run alembic revision --autogenerate -m "<desc>"` |
| Seed | `uv run python -m app.database.seed` |
| Worker (queues) | `uv run python -m app.queues.worker` (or `celery -A app.queues.celery worker`) |
| Start (prod) | `gunicorn app.main:app -k uvicorn.workers.UvicornWorker` |
| Full dev stack (app + infra) | `docker compose -f docker/compose/docker-compose.dev.yml up` |
| Infra only (no app) | `docker compose -f docker/compose/docker-compose.images.yml up` |

Build, `/review` and `/solve` run exactly these — keep them accurate.

## Folder structure

Absolute imports rooted at the `app` package (`from app.modules...`,
`from app.configs...`, `from app.shared...`). No deep `..`-relative chains.

```
app/
├── main.py                    ← bootstrap: create_app() + lifespan (startup/shutdown)
├── configs/                   ← settings (pydantic-settings), database (async engine), redis, kafka, rabbitmq, openapi
├── database/
│   ├── database.py            ← async engine + session factory + get_session dependency
│   ├── base.py                ← DeclarativeBase, metadata, mixins (timestamps, soft-delete)
│   ├── seed.py                ← seed runner
│   ├── migrations/            ← Alembic env.py + versions/*.py (forward-only)
│   └── alembic.ini
├── events/                    ← event_service, event_topics, publishers/, subscribers/
├── queues/                    ← queue_service, queue_names, worker.py / celery.py
├── modules/<name>/            ← one package per domain module (see Module shape)
├── routes/__init__.py         ← APIRouter that includes every module router under /api/v1
└── shared/
    ├── dependencies/          ← auth, permission, rate_limit, request_id, pagination
    ├── middleware/            ← error handler, request logger, security headers, CORS
    ├── providers/             ← email, sms, storage, stripe, telegram, realtime, cache, scheduler
    ├── utils/                 ← logger, readiness, response, transaction, password, crypto, idempotency
    ├── constants/             ← errors, roles, status
    ├── errors/                ← app_error (AppError + handlers)
    ├── i18n/                  ← translator, locales, messages
    ├── outbox/                ← outbox_repository, outbox_sweeper
    ├── cache/                 ← cache_service
    ├── schemas/              ← api (envelope models), pagination
    └── types/                 ← shared typing aliases / protocols

test/                          ← mirrors app/ (see Test structure)
Dockerfile                     ← multi-stage: development / builder / production
docker/
├── compose/                   ← docker-compose.{dev,images,staging,production}.yml
├── environments/              ← postgres.env, redis.env, kafka.env, rabbitmq.env
└── images/                    ← postgres/, redis/, kafka/, rabbitmq/, nginx/ (Dockerfile + conf each)
```

### Module shape (every `modules/<name>/`)

```
__init__.py        ← package marker
module.py          ← APIRouter aggregator; sub-routers self-prefix (e.g. /auth, /profile)
router/            ← FastAPI APIRouters (route definitions + Depends wiring)
service/           ← business logic (functions / small service classes)
repository/        ← all SQLAlchemy access (async sessions, statements)
models/            ← SQLAlchemy ORM models (DeclarativeBase) — DB row shapes
schemas/           ← Pydantic v2 request/response models
subscribers/       ← Kafka event consumers (optional)
queue/             ← queue workers (optional)
jobs/ webhooks/ utils/   ← optional, as needed
```

Every file an agent creates must fit this tree; test files follow
**Test structure** below. New top-level folders require
developer approval first.

## Test structure (HARD)

Every project built from this template uses this exact test layout. Gate 4 fails any change whose test files break any rule below.

```
test/
├── __init__.py                ← every test folder has one (no module-name clashes)
├── main_spec.py               ← lifecycle: create_app(), lifespan startup/shutdown
├── app_spec.py                ← HTTP: root API, envelope, global errors
├── setup.py                   ← self-contained env + global fixtures (pytest plugin)
├── helpers.py                 ← factories, builders, mocks (no assertions)
├── configs/                   ← settings_spec.py, database_spec.py, redis_spec.py, kafka_spec.py, …
├── database/                  ← seed_spec.py, migrations_spec.py
├── events/  queues/           ← mirror app/events, app/queues
├── modules/<name>/            ← mirrors the module: service/, repository/, router/, schemas/, …
├── shared/                    ← mirrors app/shared: dependencies/, providers/, outbox/, i18n/, …
└── e2e/                       ← app_e2e_spec.py, <module>_e2e_spec.py, migrate_e2e_spec.py
```

Source → spec mapping:

```
app/main.py                                → test/main_spec.py
app/configs/settings.py                    → test/configs/settings_spec.py
app/modules/auth/service/auth_service.py   → test/modules/auth/service/auth_service_spec.py
app/shared/outbox/outbox_sweeper.py        → test/shared/outbox/outbox_sweeper_spec.py
```

1. **One location only.** Every test file lives under `test/` at the project root — never next to a source file, never inside a module/feature folder, never in a second test folder.
2. **Fixed root files — nothing else at the root.** `main_spec.py` covers lifecycle only: app factory, startup, graceful shutdown. `app_spec.py` covers HTTP-level behavior only: root API, health, response envelope, global exception handlers, not-found. Use httpx `ASGITransport`. `setup.py` makes the suite self-contained: test env defaults (32-char secrets, test DB/Redis URLs) set before the app is imported, global fixtures and provider mocks. It is loaded as a pytest plugin (`-p test.setup`), so no `conftest.py` and no developer `.env` file are needed. `helpers.py` holds factories, builders and mocks — no assertions, no fixtures. Besides these four (and `__init__.py`), the root holds only mirrored folders and `e2e/`.
3. **Mirror the source tree.** Every other spec sits at the path of the file it tests: same folder names, same file name, plus the `_spec.py` suffix (`auth_service.py` → `auth_service_spec.py`; `test_*.py` is not used).
4. **One spec per source file.** Moving or renaming a source file moves or renames its spec in the same change.
5. **No catch-all spec.** Logic shared across the app is tested at the mirrored path of the file that owns it — never in a "global" / "misc" / "utils" spec.
6. **Specs import only source code and the helpers file** — never another spec, never a fixture defined inside another spec.
7. **End-to-end tests** live only in `test/e2e/` (Playwright), named `<area>_e2e_spec.py`. Unit/integration specs never go there; the e2e folder may hold one `helpers` file of its own (route/bridge mocks, launch fixtures).
8. **pytest discovery is configured, not assumed.** `pyproject.toml` `[tool.pytest.ini_options]` must contain `testpaths = ["test"]`, `python_files = ["*_spec.py"]`, `pythonpath = ["."]` and `addopts = "-p test.setup"`. Without `python_files`, pytest silently collects **zero** specs — a green run with 0 tests is a gate failure, not a pass. Inside a spec, test functions still start with `test_` and classes with `Test` (pytest defaults).
9. **Runner config follows the folder.** Unit run: `uv run pytest --ignore=test/e2e`; e2e: `uv run pytest test/e2e`. Coverage measures `app/`. If the config disagrees with this section, fix the config in the same change.
10. **Same tree in every template.** The root file names (`main`, `app`, `setup`, `helpers`, `e2e/`) are identical across all stacks, so a developer moving between a TS and a Python API finds the same layout. A change to this rule is applied to every template at once.
11. **Legacy layout is drift, not precedent.** If existing code or a feature spec places tests elsewhere (e.g. a module's own `tests/` folder or `*.test.ts` files), new and modified tests still follow this section; moving the old ones is its own change — surface the drift to the developer, never silently mass-move files.

## Boundary rules (HARD)

1. Routers stay thin — declare path/deps/response_model, validate (Pydantic), delegate to a service, return. No business logic.
2. Business logic lives in services; **all DB access lives in repositories** (async
   SQLAlchemy `select()`/`insert()` statements via the session — never raw f-string SQL).
3. No ORM models returned to the client — map to Pydantic response schemas via the envelope.
4. Modules do not import each other's repositories/services directly — cross-module
   communication goes through Kafka events or shared providers.
5. Module routers self-prefix and are aggregated in `routes/__init__.py`, included at `/api/v1`.
6. Never mutate shared/request state in place — return new objects (immutability everywhere).
7. Multi-write operations run inside one transaction (`shared/utils/transaction.py` / session `begin()`).

## Cross-cutting invariants

- **Env validated at boot** with pydantic-settings (`configs/settings.py`); invalid env → fail fast at import/lifespan.
- **Secrets ≥ 32 chars** (JWT access/refresh, session token) — enforced by validators on Settings.
- **Migrations** Alembic, forward-only, reviewed; `uuid` (or `gen_random_uuid()`) PKs;
  `TIMESTAMPTZ` timestamps; soft deletes via `deleted_at`.
- **Graceful shutdown** via lifespan: drain WebSockets → stop outbox sweeper/consumers → dispose engine → close redis, with a force-exit guard.
- **Health endpoints**: `/health` + `/health/live` (liveness), `/health/ready`
  (readiness probes Postgres/Redis/Kafka/RabbitMQ, returns 503 if any is down).
- **Response envelope** (`shared/schemas/api.py`):
  - success: `{ success: true, data, meta? }`
  - error: `{ success: false, error: { code, message, fields? } }`
  - paginated: `data` is the items array, `meta: { page, limit, total, total_pages }`
- All user-facing strings go through i18n (`shared/i18n`).
- **Docker networking** — two dev modes share one named Docker network. The full
  stack (`docker-compose.dev.yml`) runs the app **plus** Postgres/Redis/Kafka/RabbitMQ;
  infra-only (`docker-compose.images.yml`) runs just infra while the app runs on the
  host via `uv run uvicorn app.main:app --reload`. **Inside Docker, reach infra by
  Compose service name — never `localhost`**: `DATABASE_URL=postgresql+asyncpg://…@postgres:5432/<db>`,
  `REDIS_URL=redis://redis:6379`, Kafka brokers `kafka:9092` (internal listener),
  RabbitMQ `amqp://rabbitmq:5672`. On the host against infra-only, use `localhost`
  + the published ports. `.env.example` documents both forms.

## Decisions log

Locked decisions agents must not re-litigate.

- **Async SQLAlchemy 2.0 over sync / ORM-lite** — repositories use the async engine
  (asyncpg) with `select()` constructs and typed models; no sync DB calls in the request path.
- **Alembic migrations** — schema changes are reviewed, forward-only revisions; no
  `create_all` in production paths.
- **Transactional outbox for events** — publishers write domain events in the
  caller's transaction; a sweeper publishes them to Kafka, so events commit
  atomically with state changes.
- **Pydantic v2 everywhere** — request/response validation and env settings; ORM
  models stay internal and never cross the wire directly.
- **Modular monolith** — one deployable, domain modules isolated by package + event
  boundaries (not separate services).
- **Compose service names as hosts on a shared network** — containers join one named
  Docker network and address each other by Compose service name (`postgres`, `redis`,
  `kafka`, `rabbitmq`); `localhost` is reserved for the host-app-against-infra-only mode.
