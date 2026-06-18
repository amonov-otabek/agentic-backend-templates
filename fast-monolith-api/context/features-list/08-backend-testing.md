# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: draft
- Depends on: FEAT-02 .. FEAT-07 (the modules under test) + FEAT-01 (infra)

> TO BUILD on the FastAPI foundation. Makes features 01–07 a fully green,
> repeatable, CI-gated test suite. No new product features.

## Goal

Make the backend a fully green, repeatable, CI-gated test suite: unit +
integration tests for every module against real local infra, a coverage floor of
**80%+**, shared fixtures and test settings, and a CI gate that runs lint,
typecheck, migrations, and tests on merge.

## Test stack (wired in FEAT-01)

- **pytest + pytest-asyncio**; httpx `ASGITransport` against `create_app()` (no live server needed).
- Real-infra integration against local Docker brokers; a dedicated test database + test Redis DB index.
- `conftest.py` fixtures: an async app client, a DB session/transaction-rollback fixture, an authenticated-user fixture, and broker fixtures.
- Test settings override secrets with ≥32-char test values and point at the test DB/Redis; the env is set before the app imports.
- Commands: `uv run pytest` · `uv run pytest --cov=app --cov-report=term-missing`.

## Scope

1. **Unit tests** — password hashing, JWT/token service, 2FA (pyotp), validators/schemas, response-envelope helpers, cache service.
2. **Integration tests (per module)** — happy path + at least one error path per public route, asserting on the error envelope `error.code` (not message text, since messages are i18n-localized):
   - identity: register/login, refresh rotation, verification, 2FA cycle, sessions/devices, addresses (max-5/ownership), switch-role, admin suspend/reactivate/roles + exclusivity.
   - analytics: ingest + query + rollup; dashboard/DAU/MAU.
   - audit: viewer filters + alert resolve; subscriber append-only.
   - payment: create/refund, invoices, raw-body webhook signature verification + idempotent replay.
   - notification: feed/unread/read + preferences; subscriber dispatch.
   - message: enqueue → worker delivery (provider stubbed) success + failure; welcome-on-registered.
3. **Coverage + CI** — per-module coverage floors (overall 80%+); a CI workflow that runs ruff + mypy + alembic migrations + pytest against an ephemeral test DB.

## Acceptance Criteria

- [ ] `uv run pytest` is fully green (0 failing) across all module suites.
- [ ] Shared fixtures exist (async client, DB session/rollback, auth user, brokers) and test settings override secrets + DB/Redis targets before app import.
- [ ] Each module has unit + integration coverage; each public route has a happy path + ≥1 error path; error assertions use `error.code`.
- [ ] Payment webhook test verifies raw-body signature handling and idempotent replay.
- [ ] `uv run pytest --cov=app` meets the agreed floors (overall ≥ 80%); a coverage report is produced.
- [ ] CI gates lint (ruff), typecheck (mypy), migrations (alembic), and tests on an ephemeral test database.
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Tasks

<!-- Left for /parse-features to decompose. -->
