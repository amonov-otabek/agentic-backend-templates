# Project Standards

Implementation rules for all code. The canonical standards for the planned
`backends/django-python` stack. Backend-only project — UI rules do not apply.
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

## Python / Django

- **PEP 8** enforced by `ruff` + `black`; `mypy` runs clean (no `# type: ignore`
  without a reason). Line length and import order come from the repo config.
- **Type hints everywhere** — annotate function params and returns; avoid `Any`,
  prefer precise types or `typing`/`TypedDict`. No casts to silence the checker.
- Use absolute imports from the `apps` namespace (`apps.identity.services`), never
  deep relative `..` chains.
- Explicit return types on service and repository functions.
- Validate all external input (body, query, path) with a DRF serializer at the boundary.

## Layered app rules

- **Views** thin: parse request → validate with a serializer → call a service → return
  a DRF `Response`. No business logic, no ORM queries.
- **Services** hold business logic, exported as module-level functions. They orchestrate
  repositories, providers, Celery tasks, and transactions.
- **Repositories** own all ORM access — querysets, custom managers, `select_related` /
  `prefetch_related`. No `.objects.` queries anywhere else.
- **Models** define the schema (Django `Model`); keep behavior thin — validation and
  invariants belong in services, not fat models.
- **Serializers** are the validation + output-shaping layer, one per input/output surface.

## Responses & errors

- Every response uses the shared envelope — emitted automatically by
  `EnvelopeJSONRenderer` and the `custom_exception_handler` (`apps/core/`). Use the
  `apps/core/responses.py` helpers; never hand-build a response dict.
- Errors flow through `AppError` (and DRF's `APIException` subclasses) into the custom
  exception handler. Never send ad-hoc error shapes.
- Never leak internals (tracebacks, SQL, secrets) in responses; `DEBUG=False` in prod;
  log full context server-side via `structlog` (prefix the log with the operation).
- No bare `except:` and no silently swallowed exceptions; expected failures
  (validation, not-found, conflict) are flow.

## Async wiring

- Anything slow or external (email, SMS, reconciliation, fan-out) runs as a **Celery
  task** — never block the request thread.
- Multi-write operations run inside `transaction.atomic()`.
- Emit domain events via the outbox (write the outbox row in the caller's
  `transaction.atomic()`) — never publish to Kafka directly from a service mid-transaction.
- Use `transaction.on_commit()` to enqueue Celery tasks that depend on committed state.

## Database

- Migrations are Django-generated (`makemigrations`), forward-only, and reversible
  where practical. Schema changes go through migrations only — never edit the DB by hand.
- `UUIDField` PKs (`default=uuid.uuid4`); tz-aware `DateTimeField`; `created_at` /
  `updated_at` on every table (via `TimeStampedModel`); soft delete via `deleted_at`
  (via `SoftDeleteModel`) where applicable.
- Guard against N+1: repositories use `select_related` / `prefetch_related`; index
  fields that are filtered or joined.

## Local dev & Docker networking

- Two dev modes: **(a) full stack in Docker** — the dev compose
  (`docker compose -f docker/compose/docker-compose.dev.yml up`) runs the app + Postgres +
  Redis + Kafka + RabbitMQ; **(b) infra-only** —
  (`docker compose -f docker/compose/docker-compose.images.yml up`) runs just infra while
  the app runs on the host (`uv run python manage.py runserver`).
- All containers join **one shared named Docker network**; the compose file declares it and
  attaches every service. Inside Docker, the app reaches infra by **Compose service name as
  host — never `localhost`**: `DATABASE_URL=postgresql://…@postgres:5432/<db>`,
  `REDIS_URL=redis://redis:6379`, Kafka brokers `kafka:9092` (internal listener),
  Celery/RabbitMQ broker `amqp://rabbitmq:5672`.
- App **on the host** against infra-only Docker → use `localhost` + the published ports
  (e.g. `localhost:5432`, `localhost:9094`).
- `.env.example` documents both forms with the canonical env-var names; never hardcode hosts —
  read them from env (`django-environ`, validated at startup).

## Security

- Secrets only via env (loaded by `django-environ`, validated at startup); secrets
  ≥ 32 chars. Never hardcode. `DEBUG=False`, `ALLOWED_HOSTS` set in prod.
- Argon2 (or bcrypt) password hasher; `simplejwt` for access/refresh; `pyotp` for 2FA.
- Security settings applied in prod settings (HSTS, secure cookies, `SECURE_SSL_REDIRECT`,
  CORS via `django-cors-headers`); DRF throttling on auth-sensitive endpoints.
- Protected views declare `permission_classes`; default-deny via a project-wide
  `DEFAULT_PERMISSION_CLASSES` of `IsAuthenticated`, opened up per public endpoint.
- Stripe/Telegram webhook bodies stay raw bytes for signature verification.
- Never log tokens, passwords, or PII.

## i18n

- All user-facing strings resolve through Django i18n (`gettext` / `gettext_lazy`) —
  no hardcoded message text in responses; assert on `error.code`, not message text.

## Testing

- **Where tests live (HARD):** every test file goes in `test/` (`main_spec.py`, `app_spec.py`, `setup.py`, `helpers.py`, `e2e/`), at the path that
  mirrors its source file — see `context/architecture.md` → **Test structure**. Never beside a
  source file, never inside a module/feature folder. `setup` keeps the suite
  self-contained: tests run on a clean checkout with no developer `.env`.
- `pytest` + `pytest-django` for unit/integration; `factory_boy` for fixtures. New
  behavior ships with a happy-path test plus at least one edge/error case. Target
  **80%+ coverage** (`pytest --cov`).
- TDD workflow: write the failing test first (RED), implement to green, refactor.
- Pre-existing tests stay green; a change that breaks them is not done.

## Comments, TODOs, dependencies

- Comments explain *why*, where the code can't. No TODO/FIXME/HACK without a linked bug or feature.
- Prefer existing dependencies; a new one requires developer approval (note it in the build report).
- Before using any third-party library, load its installed skill if present or verify
  against the installed version's docs — APIs drift, training data goes stale.
- `uv` is the dependency manager (see `context/architecture.md`); do not introduce a
  second lockfile.
