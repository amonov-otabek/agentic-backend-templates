# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: todo
- Depends on: FEAT-02..07 (the modules under test)
- App: `fastify-monolith-api`

## Goal

Make the backend a **fully green, repeatable, CI-gated** test suite: unit +
integration tests against real infra via Vitest, Playwright e2e on critical flows,
coverage floors, and a CI gate. No new product features.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Test layout matches `context/architecture.md` → Test structure: every existing test is moved to its mirrored path and renamed to the stack suffix; nothing test-related remains under the source root; runner config (globs, setup file, e2e dir, coverage root) points at the test folder; the collected-test count is not lower after the move.
- [ ] `pnpm test` is fully green across all module suites (real infra, `fileParallelism: false`).
- [ ] Every public `/api/v1` route has at least a happy path + one error path via `app.inject()`; tests assert on `error.code`.
- [ ] Auth-protected routes are tested for 401 without a token and 403 for insufficient role.
- [ ] Outbox → sweeper → subscriber idempotency is covered (redelivery does not double-process).
- [ ] Webhook signature verification (Stripe raw body) is covered: valid settles, invalid → 400.
- [ ] Playwright e2e covers the auth lifecycle on a booted server.
- [ ] `pnpm run test:coverage` (v8 provider) meets the agreed per-module floors; report committed.
- [ ] CI (`ci-checking.yml`) gates lint + typecheck/build + tests on ephemeral infra.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables

None (consumes the tables of FEAT-02..07; relies on migrations + a test database
reset between runs).

### Events emitted / consumed

None new (asserts on the events emitted/consumed by FEAT-02..07).

## Notes

### Test layout (HARD)

All tests in this feature follow `context/architecture.md` → **Test structure**: `test/` — `main.spec.ts`, `app.spec.ts`, `setup.ts`, `helpers.ts`, folders mirroring `src/` (`*.spec.ts`), `e2e/` (`*.e2e-spec.ts`). Any path elsewhere in this spec that sits outside that layout (`src/**/tests/`, `src/test/`, a root `tests/` or `e2e/`, `*.test.*`, `conftest.py`) describes the current/legacy suite — it is migrated by this feature, never extended.

### Test stack (wired in FEAT-01)

- **Vitest** — `*.spec.ts` under `test/`, mirroring `src/` (modules, `shared/`, configs, database); legacy module `tests/*.test.ts` are migrated.
- Integration tests use Fastify's `app.inject()` against `buildApp()` (no network sockets), hitting **real local infra** (Postgres / Redis / Kafka / RabbitMQ via Docker Compose).
- `test/setup.ts` sets safe test env (32-char secrets, generous `DB_POOL_MAX`, `OAUTH_CALLBACK_SECRET`); `NODE_ENV=test` disables the message worker/subscriber boot.
- `fileParallelism: false` — suites run serially to share infra safely.
- Coverage uses the **v8** provider (`vitest.config.ts`).
- **Playwright** for e2e against a booted server on critical flows; the e2e spec is `test/e2e/auth-payment.e2e-spec.ts`.
- Commands: `pnpm test` · `pnpm run test:coverage` · `pnpm run e2e`.

### Scope

1. **Unit tests** — `shared/utils` (bcrypt, crypto, idempotency, validator, response, transaction), `shared/cache`, and per-module pure services (token, twofa, validators).
2. **Integration tests** — every public `/api/v1` route via `app.inject()`: identity (auth, password, 2FA, oauth, sessions, devices, security, profile, admin), message, audit, analytic, notification, payment. Happy path + at least one error path per route. Assert on `error.code`, never on i18n message text.
3. **Event-path tests** — outbox publish → sweeper → subscriber idempotency (`processed_events` dedupe); message `UserSignedUp` → welcome.
4. **E2E (Playwright)** — sign-up → verify → sign-in → refresh → access a protected route → logout, against a booted server.
5. **Coverage + CI** — `test:coverage` floors; `.github/workflows/ci-checking.yml` runs lint + typecheck + tests with pnpm (`pnpm install --frozen-lockfile`, `pnpm lint`, `pnpm exec tsc --noEmit`, `pnpm test`) against an ephemeral infra stack.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
