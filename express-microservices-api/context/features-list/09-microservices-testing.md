# Feature 09 — Microservices Testing

- Feature ID: FEAT-09
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: FEAT-01, FEAT-02, FEAT-03, FEAT-04, FEAT-05, FEAT-06, FEAT-07, FEAT-08

> Template state: kit-only spec. Each service ships its own Vitest suite running
> against real local infra with its own test database; the `packages/shared-contracts`
> schemas back consumer-driven contract tests across services; and a gateway-level
> end-to-end suite exercises a cross-service flow through the public surface. No new
> product features — this keeps the whole fleet green, gated, and contract-safe.

## Goal

Make the fleet (gateway + 6 services + shared-contracts, features 01–08) a fully
green, repeatable, CI-gated test suite: per-service unit + integration tests against
real infra, consumer-driven **contract tests** against the shared-contracts event/API
schemas, and **end-to-end tests through the gateway** for critical cross-service flows.

## Test layout (HARD)

All tests in this feature follow `context/architecture.md` → **Test structure**: each deployable's own `test/` (`gateway/test/`, `services/<name>-service/test/`, `packages/shared-contracts/test/`) — `main.spec.ts`, `app.spec.ts`, `setup.ts`, `helpers.ts`, folders mirroring that app's `src/` (`*.spec.ts`), `contract/`; e2e only in `gateway/test/e2e/`. Any path elsewhere in this spec that sits outside that layout (`src/**/tests/`, `src/test/`, a root `tests/` or `e2e/`, `*.test.*`, `conftest.py`) describes the current/legacy suite — it is migrated by this feature, never extended.

## Test layers

1. **Per-service unit + integration** — each service has its own Vitest suite under
   `services/<name>-service/test/**/*.spec.ts` (mirroring that service's `src/`), run via `pnpm --filter @app/<name>-service test`
   and across the fleet with `pnpm -r test`. Integration tests run against the real
   local Docker brokers (Postgres, Redis, Kafka, RabbitMQ); each service uses its
   **own test database** (`<name>_db`) and Supertest drives that service's `buildApp()`
   directly (services mount routers bare — no `/api/v1` prefix). A service is tested in
   isolation: its own DB + mocked peers/events, never spinning up the whole fleet.
2. **Contract tests (consumer-driven, mandatory at every boundary)** — assert
   producer/consumer compatibility against `packages/shared-contracts`:
   - every emitted domain event payload validates against its shared-contracts Zod
     schema (producer side), and every subscriber's expected payload validates against
     the same schema (consumer side) — e.g. identity's `UserSignedUp` ⇄ message /
     analytic / notification consumers.
   - cross-service DTOs (e.g. `UserSummary`) are asserted against their shared-contracts
     type, and the response envelope / `ErrorCode` set is asserted identical across
     services. Contract specs live in `<app>/test/contract/`. Run via `pnpm -r test -- contract`.
3. **End-to-end through the gateway** — a Vitest/Supertest (or Playwright) suite in `gateway/test/e2e/` hits
   the public `/api/v1/*` surface on the gateway and asserts a full cross-service flow,
   e.g. **sign-up → `UserSignedUp` event → welcome message (message-service) + signup
   metric (analytic-service) + welcome notification (notification-service)**. Verifies
   gateway JWT verification + identity-header injection, path-prefix proxying, envelope
   passthrough, and event-driven fan-out across DB boundaries.

## Test env conventions

- `test/setup.ts` (per service) sets safe test env defaults: **32-char secrets**
  (JWT access/refresh, session token), a **per-service DB pool** (`DB_POOL_MAX`) sized
  for fire-and-forget writes, `OAUTH_CALLBACK_SECRET` / `TELEGRAM_WEBHOOK_SECRET` where
  the service needs them, and points each service at its own `<name>_db`.
- `NODE_ENV=test` **disables workers and subscribers** (no RabbitMQ worker, no Kafka
  consumer, no outbox sweeper auto-start) so tests drive pipelines explicitly.
- `fileParallelism: false`; integration tests truncate high-write tables at setup while
  preserving seeded rows (roles/permissions). Each service owns its `vitest.config.ts`.
- Assert on `error.code` (i18n via shared-contracts), never on message text.
- Contract + e2e suites read schemas from the built `@app/shared-contracts`
  (`pnpm --filter @app/shared-contracts build` first).

## Scope

1. **Keep every service suite green** — identity, message, notification, payment,
   audit, analytic each ship a passing unit + integration suite against real infra.
2. **Cover net-new code** — every public route (its gateway path) gets a happy path +
   ≥1 error path; every subscriber gets a dedupe (`processed_events`) test.
3. **Contract tests at each boundary** — producer/consumer schema compatibility +
   DTO/envelope/`ErrorCode` parity, all against shared-contracts.
4. **e2e** — at least one cross-service flow through the gateway (sign-up fan-out above).
5. **CI** — fleet-wide gate runs `pnpm -r lint`, `pnpm -r exec tsc --noEmit`,
   `pnpm -r test` (incl. contract tests), and the gateway e2e suite.

## Database tables

None owned — exercises the tables owned by FEAT-04..08 (each in its own service DB)
against real infra.

## Events emitted / consumed

None owned — tests **assert** that producers/consumers behave: outbox publish +
subscriber dedupe via each service's `processed_events`, and payload compatibility
against shared-contracts schemas.

## Acceptance criteria

- [ ] Test layout matches `context/architecture.md` → Test structure: every existing test is moved to its mirrored path and renamed to the stack suffix; nothing test-related remains under the source root; runner config (globs, setup file, e2e dir, coverage root) points at the test folder; the collected-test count is not lower after the move.
- [ ] `pnpm -r test` is fully green (0 failing) across every workspace package.
- [ ] Each service has its own Vitest suite + test DB (`<name>_db`); integration runs against real infra; `fileParallelism: false`; 32-char secret env defaults and a per-service DB pool set in `test/setup.ts`.
- [ ] Each public route has a happy path + ≥1 error path; assertions check `error.code` (shared-contracts), not message text.
- [ ] Contract tests pass at every boundary: emitted-event and consumer payloads both validate against the shared-contracts schema; cross-service DTOs + envelope + `ErrorCode` set are asserted against shared-contracts.
- [ ] Workers, subscribers, and the outbox sweeper stay off under `NODE_ENV=test`; subscriber dedupe (`processed_events`) is tested explicitly.
- [ ] At least one gateway e2e flow passes end to end across services (e.g. sign-up → `UserSignedUp` → welcome message + analytics + notification).
- [ ] CI gates `pnpm -r lint` + `pnpm -r exec tsc --noEmit` + `pnpm -r test` (incl. contract tests) + the gateway e2e suite.
- [ ] Lint, typecheck, native build, and tests pass.

## Tasks

<!-- Left for /parse-features to decompose: per-service vitest.config + test/setup
     (own test DB, 32-char secrets, per-service pool, workers/subscribers off),
     green the per-service unit/integration suites, add consumer-driven contract
     tests against shared-contracts event/DTO/ErrorCode schemas at each boundary,
     add the gateway e2e cross-service flow, and wire the fleet-wide CI gate. -->
