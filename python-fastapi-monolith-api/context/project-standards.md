# Project Standards

Implementation rules for all code. The canonical FastAPI sibling to the
`typescript-express-monolith-api` reference. Backend-only project — UI rules do not apply.
Treat as locked.

## Engineering mindset

1. **Think first** — read the feature file and relevant context before writing code.
2. **Scope is sacred** — build what the capability says; nothing more, nothing less.
3. **Every change is verifiable** — if it can't be tested or observed, it isn't done.
4. **Clean over clever** — boring, readable code wins.
5. **One thing at a time** — never mix refactoring with feature work.
6. **Failures are expected** — handle errors as first-class flow.
7. **Fix root causes** — never patch symptoms or wrap broken code.

## Write the smallest complete change

Adapted from Ponytail by DietrichGebert (MIT) — https://github.com/DietrichGebert/ponytail.

Before writing, list every place the change must reach (callers, tests, fixtures, config,
exports). Then take the first option that fully works:

1. Does it need to exist? Skip features, options and flexibility nobody asked for — and name
   what you skipped in one line.
2. Already in this codebase (a helper, component, service, pattern)? Use it the way the
   surrounding code does.
3. The standard library or a platform feature? Use it — unless the project has its own.
4. An installed dependency? Use it. Never add a dependency for a few lines.
5. Otherwise: the minimum code that works — no wrapper, abstraction, config or "for later"
   code nobody asked for. Deleting beats adding.

Be lazy about the solution, never about the change itself. **Never cut:** validation at trust
boundaries, error handling that prevents data loss, security, accessibility, tests for
non-trivial logic, anything the developer asked for.

A known limit taken on purpose gets one comment where it lives:
`shortcut: <the limit>, <when to upgrade>` (e.g. `// shortcut: no rate limit, add before public
launch`). `kit_check.py --debt` lists them all.

## Python / FastAPI

- PEP 8 + ruff + black; ruff config is the single source of lint truth, black owns formatting.
- **Type hints everywhere** — every function signature (params + return) is typed.
  `mypy app` is a gate; no untyped defs, no implicit `Any`.
- No bare `# type: ignore` to silence errors — fix the type or narrow with `cast`/guards, with a why-comment.
- Absolute imports rooted at `app` (`from app.shared...`); no deep `..`-relative chains.
- **Async discipline**: route handlers, services touching I/O, and repositories are
  `async def`. Never call blocking I/O in the event loop — offload to `run_in_executor`/threadpool.
- Validate all external input (body, path, query) with Pydantic v2 at the boundary.

## Layered module rules

- **Routers** thin: declare path + `Depends` + `response_model`, accept validated
  Pydantic input → call a service → return data. No business logic, no DB access.
- **Services** hold business logic, exported as `async` functions (or small service
  classes). They orchestrate repositories, providers, and transactions.
- **Repositories** own all DB access — async SQLAlchemy via the session
  (`select()`, `insert()`, etc.). No queries anywhere else; never build SQL with f-strings.
- **Models** are SQLAlchemy ORM classes for row shapes — no business behavior.
- **Schemas** are Pydantic v2 models, one set per input/output surface.

## Responses & errors

- Every response uses the shared envelope (`shared/utils/response.py`):
  `success` / `created` / `no_content` / `paginated` / `error` helpers returning the envelope models.
- Errors flow through `AppError` (`shared/errors/app_error.py`) and registered FastAPI
  exception handlers. Never return ad-hoc error shapes or raw `HTTPException` JSON.
- Never leak internals (tracebacks, SQL, secrets) in responses; log full context
  server-side via `structlog` (bind the operation name).
- No silent `except`; expected failures (validation, not-found, conflict) are flow, raised as typed `AppError`s.

## Async wiring

- DB sessions come from a `get_session` dependency (`Depends`); the request owns one session/scope.
- Multi-write operations run inside one transaction (`async with session.begin()` /
  `shared/utils/transaction.py`).
- Emit domain events via the outbox (publisher writes in the caller's transaction) —
  never produce to Kafka directly from a service mid-transaction.

## Database

- Migrations are Alembic revisions, forward-only and reviewed (autogenerate is a
  starting point, not the final diff). Schema changes go through migrations only — no `create_all` in app/prod paths.
- UUID PKs (`gen_random_uuid()` / app-generated); `TIMESTAMPTZ` for all timestamps;
  `created_at`/`updated_at` on every table; soft delete via `deleted_at` where applicable.

## Security

- Secrets only via env (validated by pydantic-settings at boot); secrets ≥ 32 chars. Never hardcode.
- `passlib[bcrypt]` for password hashing; JWT (`python-jose`) for access/refresh; `pyotp` for 2FA.
- Security middleware (CORS, security headers, rate-limit) registered in `create_app`.
  Protected routes pass through `auth` + `permission` dependencies before the handler.
- Stripe/Telegram webhook bodies stay raw bytes for signature verification.
- Never log tokens, passwords, or PII.

## Local dev & Docker networking

- Two dev modes, both off one named Docker network declared by compose:
  - **Full stack** — `docker compose -f docker/compose/docker-compose.dev.yml up`
    runs the app plus Postgres/Redis/Kafka/RabbitMQ.
  - **Infra only** — `docker compose -f docker/compose/docker-compose.images.yml up`
    runs just infra; the app runs on the host via `uv run uvicorn app.main:app --reload`.
- **App inside Docker reaches infra by Compose service name — never `localhost`**:
  `DATABASE_URL=postgresql+asyncpg://…@postgres:5432/<db>`, `REDIS_URL=redis://redis:6379`,
  Kafka brokers `kafka:9092` (internal listener), RabbitMQ `amqp://rabbitmq:5672`.
- **App on the host against infra-only** → use `localhost` + the published ports.
- `.env.example` documents both forms; every container attaches to the shared network.

## i18n

- All user-facing strings resolve through `shared/i18n` — no hardcoded message text in responses.

## Testing

- **Where tests live (HARD):** every test file goes in `test/` (`main_spec.py`, `app_spec.py`, `setup.py`, `helpers.py`, `e2e/`), at the path that
  mirrors its source file — see `context/architecture.md` → **Test structure**. Never beside a
  source file, never inside a module/feature folder. `setup` keeps the suite
  self-contained: tests run on a clean checkout with no developer `.env`.
- pytest + pytest-asyncio for unit/integration; httpx `ASGITransport` for HTTP-level
  tests; Playwright for e2e. New behavior ships with a happy-path test plus at least
  one edge/error case. Target ≥ 80% coverage.
- TDD is the default: write the failing test (RED), implement (GREEN), refactor.
- Pre-existing tests stay green; a change that breaks them is not done.

## Comments, TODOs, dependencies

- Comments explain *why*, where the code can't. No TODO/FIXME/HACK without a linked bug or feature.
- Prefer existing dependencies; a new one requires developer approval (note it in the build report).
- Before using any third-party library, load its installed skill if present or verify
  against the installed version's docs — APIs drift, training data goes stale.
- uv is the dependency manager (see `context/architecture.md`); do not introduce a second lockfile.
