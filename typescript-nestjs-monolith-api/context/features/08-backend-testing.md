# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: todo
- Depends on: FEAT-02..07 (the modules under test) + FEAT-01 (infra)
- App: `typescript-nestjs-monolith-api`
- Contract: not needed (test suite)

> Build it with "build FEAT-08"; `/review 08` records what works.

## Goal

Make the backend (features 01–07) a **fully green, repeatable, CI-gated** Jest
suite running against real local infra: unit tests for utilities/services and
integration tests for endpoints (real Postgres/Redis/Kafka/RabbitMQ). No new
product features.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Test layout matches `context/architecture.md` → Test structure: every spec sits at its mirrored path with the stack suffix; nothing test-related lives under the source root; runner config (globs, setup file, e2e dir, coverage root) points at the test folder.
- [ ] `pnpm test` is fully green (0 failing) across all suites.
- [ ] Every public `/api/v1` route has integration coverage: happy path + ≥ 1 error path, asserting the envelope and `error.code`.
- [ ] The **payment** module has specs covering create / refund / webhook at `test/modules/payment-module/**`.
- [ ] An e2e layer in `test/e2e/` (`*.e2e-spec.ts`, `jest-e2e.json`, `test:e2e` script) passes the critical flows (auth lifecycle, payment settle, message delivery).
- [ ] A coverage gate (`coverageThreshold` + `collectCoverageFrom` in `jest.config.js`) is met by `pnpm test:cov`.
- [ ] CI (`ci-checking.yml`) runs lint, typecheck, build and `pnpm test:cov` with an ephemeral test DB and brokers (service containers).
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

See the Notes below and `context/api-context.md`.

## Notes

### Test layout (HARD)

All tests in this feature follow `context/architecture.md` → **Test structure**: `test/` — `main.spec.ts`, `app.spec.ts`, `setup.ts`, `helpers.ts`, folders mirroring `src/` (`*.spec.ts`), `e2e/` (`*.e2e-spec.ts`).

### Test stack (wired in FEAT-01)

- **Jest** + `ts-jest`, `*.spec.ts` under `src/**`, `maxWorkers: 1`,
  `testTimeout: 30000`. Path aliases mapped via `pathsToModuleNameMapper`.
- `tests/setup.ts` (`setupFiles`) provides safe env defaults: `NODE_ENV=test`,
  32-char `JWT_SECRET` / `JWT_REFRESH_SECRET` / `SESSION_TOKEN_SECRET`,
  `DB_POOL_MAX=30`, `OAUTH_CALLBACK_SECRET`, `TELEGRAM_WEBHOOK_SECRET`.
  `tests/global-setup.ts` (`globalSetup`) prepares high-write tables once.
- Real-infra integration against local Docker brokers (Postgres/Redis/Kafka/RabbitMQ).
- Boot Nest with `@nestjs/testing` on the Fastify adapter; message worker +
  subscribers stay off under `NODE_ENV=test`.
- Commands: `pnpm test` · `pnpm test:cov`.

### Scope

1. **Unit tests** — crypto, bcrypt, token, 2FA, validators, response/pagination
   helpers, and pure service functions across modules.
2. **Integration tests** — every public `/api/v1` route per module against real
   infra: happy path + ≥ 1 error path. Assert on the response envelope and on
   stable `error.code` (never localized message text).
3. **e2e** — critical flows end to end: sign-up → verify →
   sign-in → refresh → protected route → logout; payment intent → webhook → settle;
   message enqueue → worker delivery. Needs an e2e harness
   (`*.e2e-spec.ts`, `jest-e2e.json`, `test:e2e` script).
4. **Coverage + CI** — add a `coverageThreshold` / `collectCoverageFrom`
   to `jest.config.js` and run `pnpm test:cov`. The CI workflow (`ci-checking.yml`)
   runs lint, typecheck, build and tests with Postgres/
   Redis/Kafka/RabbitMQ service containers (an ephemeral test DB).

### Conventions

- Assert `error.code`, not message text (errors are i18n-localized by `ErrorCode`).
- Tests are isolated and order-independent; `maxWorkers: 1` because real-infra
  suites share DB/Redis state.
- Generous DB pool in tests (`DB_POOL_MAX=30`) for fire-and-forget audit/security writes.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
