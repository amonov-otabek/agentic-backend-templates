# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: FEAT-02..FEAT-07 (the modules under test) + FEAT-01 (infra)

> TO BUILD — empty project. This spec describes the planned test suite that
> makes features 01–07 a fully green, repeatable, CI-gated suite. No new
> product features.

## Goal

Make the backend (features 01–07) a **fully green, repeatable, CI-gated**
`pytest` suite running against real infra: unit + integration coverage for
every app, a `test` settings module + fixtures, coverage at 80%+, and a CI
gate on lint + typecheck + tests.

## Test stack (wired in FEAT-01)

- **`pytest` + `pytest-django`**, `factory_boy` for fixtures, `pytest-cov` for coverage.
- `config/settings/test.py` test settings: 32-char secrets, generous DB pool, Celery `task_always_eager` (or a real broker for integration), message worker/subscriber disabled.
- Real-infra integration against local Docker brokers (Postgres/Redis/Kafka); a dedicated test database created/migrated by `pytest-django`.
- Commands: `pytest` · `pytest --cov --cov-report=term-missing`.

## Scope

1. **Unit tests** — services, repositories, serializers, permission classes, the envelope renderer/exception handler, and utilities, per app.
2. **Integration tests** — DRF endpoints for each app (identity, analytics, audit, payment, notification, message): happy path + ≥1 error path per public route, asserting on the envelope and `error.code` (not message text).
3. **Event/outbox tests** — outbox write-in-transaction, the sweeper publishing to Kafka, and consumer idempotency via `processed_events`.
4. **Coverage + CI** — `pytest --cov` with an 80%+ floor; wire `.github/workflows/ci-checking.yml` to run ruff + mypy + pytest against an ephemeral test database.

## Database tables

None — tests exercise the models created by FEAT-01..07; `pytest-django`
provisions and migrates an isolated test database.

## Events

- Emitted/consumed: tests assert that domain events are written to the outbox and that subscribers consume them idempotently; no new events introduced.

## Acceptance criteria

- [ ] `pytest` is fully green (0 failing) across all app test suites.
- [ ] Each app has unit tests (services/repositories/serializers/permissions) and integration tests covering each public route's happy path + ≥1 error path.
- [ ] Tests assert on the response envelope and on `error.code` (i18n-stable), not on localized message text.
- [ ] Outbox + subscriber idempotency are covered (transactional write + sweep + dedupe).
- [ ] `pytest --cov` meets the 80%+ floor; a coverage report is produced.
- [ ] `config/settings/test.py` + `factory_boy` fixtures give isolated, repeatable runs against real infra.
- [ ] CI (`ci-checking.yml`) gates lint (ruff) + typecheck (mypy) + tests on an ephemeral test database.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Tasks (optional)

<!-- Leave for /parse-features to decompose. -->
