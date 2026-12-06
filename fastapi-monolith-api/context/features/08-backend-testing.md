# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: todo
- Depends on: FEAT-02 .. FEAT-07 (the modules under test) + FEAT-01 (infra)
- App: `fastapi-monolith-api`

> TO BUILD on the FastAPI foundation. Makes features 01–07 a fully green,
> repeatable, CI-gated test suite. No new product features.

## Goal

Make the backend a fully green, repeatable, CI-gated test suite: unit +
integration tests for every module against real local infra, a coverage floor of
**80%+**, shared fixtures and test settings, and a CI gate that runs lint,
typecheck, migrations, and tests on merge.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Test layout matches `context/architecture.md` → Test structure: every existing test is moved to its mirrored path and renamed to the stack suffix; nothing test-related remains under the source root; runner config (globs, setup file, e2e dir, coverage root) points at the test folder; the collected-test count is not lower after the move.
- [ ] `uv run pytest` is fully green (0 failing) across all module suites.
- [ ] Shared fixtures exist (async client, DB session/rollback, auth user, brokers) and test settings override secrets + DB/Redis targets before app import.
- [ ] Each module has unit + integration coverage; each public route has a happy path + ≥1 error path; error assertions use `error.code`.
- [ ] Payment webhook test verifies raw-body signature handling and idempotent replay.
- [ ] `uv run pytest --cov=app` meets the agreed floors (overall ≥ 80%); a coverage report is produced.
- [ ] CI gates lint (ruff), typecheck (mypy), migrations (alembic), and tests on an ephemeral test database.
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Contract

See the Notes below and `context/api-context.md`.

## Notes

### Test layout (HARD)

All tests in this feature follow `context/architecture.md` → **Test structure**: `test/` — `main_spec.py`, `app_spec.py`, `setup.py` (pytest plugin), `helpers.py`, folders mirroring the source (`*_spec.py`), `e2e/` (`*_e2e_spec.py`); pytest config sets `python_files = ["*_spec.py"]`. Any path elsewhere in this spec that sits outside that layout (`src/**/tests/`, `src/test/`, a root `tests/` or `e2e/`, `*.test.*`, `conftest.py`) describes the current/legacy suite — it is migrated by this feature, never extended.

### Test stack (wired in FEAT-01)

- **pytest + pytest-asyncio**; httpx `ASGITransport` against `create_app()` (no live server needed).
- Real-infra integration against local Docker brokers; a dedicated test database + test Redis DB index.
- `test/setup.py` (loaded as a pytest plugin, no `conftest.py`) fixtures: an async app client, a DB session/transaction-rollback fixture, an authenticated-user fixture, and broker fixtures.
- Test settings override secrets with ≥32-char test values and point at the test DB/Redis; the env is set before the app imports.
- Commands: `uv run pytest` · `uv run pytest --cov=app --cov-report=term-missing`. Discovery: `testpaths = ["test"]`, `python_files = ["*_spec.py"]`, `pythonpath = ["."]`, `addopts = "-p test.setup"`.

### Scope

1. **Unit tests** — password hashing, JWT/token service, 2FA (pyotp), validators/schemas, response-envelope helpers, cache service.
2. **Integration tests (per module)** — happy path + at least one error path per public route, asserting on the error envelope `error.code` (not message text, since messages are i18n-localized):
   - identity: register/login, refresh rotation, verification, 2FA cycle, sessions/devices, addresses (max-5/ownership), switch-role, admin suspend/reactivate/roles + exclusivity.
   - analytics: ingest + query + rollup; dashboard/DAU/MAU.
   - audit: viewer filters + alert resolve; subscriber append-only.
   - payment: create/refund, invoices, raw-body webhook signature verification + idempotent replay.
   - notification: feed/unread/read + preferences; subscriber dispatch.
   - message: enqueue → worker delivery (provider stubbed) success + failure; welcome-on-registered.
3. **Coverage + CI** — per-module coverage floors (overall 80%+); a CI workflow that runs ruff + mypy + alembic migrations + pytest against an ephemeral test DB.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
