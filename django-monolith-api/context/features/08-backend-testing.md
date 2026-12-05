# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: todo
- Depends on: FEAT-02..FEAT-07 (the modules under test) + FEAT-01 (infra)
- App: `django-monolith-api`

> TO BUILD — empty project. This spec describes the planned test suite that
> makes features 01–07 a fully green, repeatable, CI-gated suite. No new
> product features.

## Goal

Make the backend (features 01–07) a **fully green, repeatable, CI-gated**
`pytest` suite running against real infra: unit + integration coverage for
every app, a `test` settings module + fixtures, coverage at 80%+, and a CI
gate on lint + typecheck + tests.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Test layout matches `context/architecture.md` → Test structure: every existing test is moved to its mirrored path and renamed to the stack suffix; nothing test-related remains under the source root; runner config (globs, setup file, e2e dir, coverage root) points at the test folder; the collected-test count is not lower after the move.
- [ ] `pytest` is fully green (0 failing) across all app test suites.
- [ ] Each app has unit tests (services/repositories/serializers/permissions) and integration tests covering each public route's happy path + ≥1 error path.
- [ ] Tests assert on the response envelope and on `error.code` (i18n-stable), not on localized message text.
- [ ] Outbox + subscriber idempotency are covered (transactional write + sweep + dedupe).
- [ ] `pytest --cov` meets the 80%+ floor; a coverage report is produced.
- [ ] `config/settings/test.py` + `test/setup.py` + `factory_boy` factories in `test/helpers.py` give isolated, repeatable runs against real infra.
- [ ] CI (`ci-checking.yml`) gates lint (ruff) + typecheck (mypy) + tests on an ephemeral test database.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Contract

### Database tables

None — tests exercise the models created by FEAT-01..07; `pytest-django`
provisions and migrates an isolated test database.

### Events

- Emitted/consumed: tests assert that domain events are written to the outbox and that subscribers consume them idempotently; no new events introduced.

## Notes

### Test layout (HARD)

All tests in this feature follow `context/architecture.md` → **Test structure**: `test/` — `main_spec.py`, `app_spec.py`, `setup.py` (pytest plugin), `helpers.py`, folders mirroring the source (`*_spec.py`), `e2e/` (`*_e2e_spec.py`); pytest config sets `python_files = ["*_spec.py"]`. Any path elsewhere in this spec that sits outside that layout (`src/**/tests/`, `src/test/`, a root `tests/` or `e2e/`, `*.test.*`, `conftest.py`) describes the current/legacy suite — it is migrated by this feature, never extended.

### Test stack (wired in FEAT-01)

- **`pytest` + `pytest-django`**, `factory_boy` for fixtures, `pytest-cov` for coverage.
- `config/settings/test.py` test settings: 32-char secrets, generous DB pool, Celery `task_always_eager` (or a real broker for integration), message worker/subscriber disabled.
- Real-infra integration against local Docker brokers (Postgres/Redis/Kafka); a dedicated test database created/migrated by `pytest-django`.
- Commands: `pytest` · `pytest --cov --cov-report=term-missing`. Discovery: `testpaths = ["test"]`, `python_files = ["*_spec.py"]`, `pythonpath = ["."]`, `addopts = "-p test.setup"`; `test/setup.py` sets `DJANGO_SETTINGS_MODULE=config.settings.test`.

### Scope

1. **Unit tests** — services, repositories, serializers, permission classes, the envelope renderer/exception handler, and utilities, per app.
2. **Integration tests** — DRF endpoints for each app (identity, analytics, audit, payment, notification, message): happy path + ≥1 error path per public route, asserting on the envelope and `error.code` (not message text).
3. **Event/outbox tests** — outbox write-in-transaction, the sweeper publishing to Kafka, and consumer idempotency via `processed_events`.
4. **Coverage + CI** — `pytest --cov` with an 80%+ floor; wire `.github/workflows/ci-checking.yml` to run ruff + mypy + pytest against an ephemeral test database.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
