# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: FEAT-02..07 (the modules under test) + FEAT-01 (infra)

> Template state: Vitest unit/integration suites and a Playwright e2e spec ship
> with the template. Module/shared tests live under `src/modules/<name>/tests/*.test.ts`
> and `src/shared/tests/*.test.ts`; `vitest.config.ts` and `playwright.config.ts`
> are both at the repo root; `tests/` holds only `setup.ts` and
> `tests/e2e/auth-payment.spec.ts`. This feature keeps the suite green, gated,
> and covers any net-new module code. No new product features.

## Goal

Make the backend (features 01–07) a fully green, repeatable, CI-gated test suite:
unit + integration tests against real infra and Playwright e2e for critical flows.
(CI today gates lint + typecheck + tests; a build step and a coverage floor are
not yet enforced — see Scope.)

## Test stack

- **Vitest** — config glob `include: ['tests/**/*.test.ts', 'src/**/*.test.ts']`,
  `setupFiles: ['tests/setup.ts']`, `testTimeout: 30000`, `fileParallelism: false`,
  coverage provider `v8`. Tests live under `src/modules/<name>/tests/*.test.ts`
  and `src/shared/tests/*.test.ts`.
- Real-infra integration against the local Docker brokers (Postgres, Redis,
  Kafka, RabbitMQ); `Supertest` drives the Express app via `buildApp()`.
- **Playwright** e2e — config at repo root (`playwright.config.ts`, `testDir: ./tests/e2e`,
  webServer runs `pnpm build && node dist/server.js`); spec `tests/e2e/auth-payment.spec.ts`
  covers the critical auth → payment flow.
- `tests/setup.ts` sets safe test env defaults (32-char secrets,
  `DB_POOL_MAX=30`, `OAUTH_CALLBACK_SECRET`, `TELEGRAM_WEBHOOK_SECRET`) and
  truncates high-write tables once at setup (preserving seeded
  roles/permissions/role_permissions).
- Commands: `pnpm test` (vitest run), `pnpm e2e` (Playwright).

## Scope

1. **Keep integration suites green** — identity, message, audit, analytic,
   notification, and payment all ship with passing integration suites against
   real infra.
2. **Cover net-new module code** — every public route gets a happy path + at
   least one error path; assert on `error.code` (i18n), never message text.
3. **e2e** — Playwright covers the critical cross-module flow(s).
4. **CI** — `.github/workflows/ci-checking.yml` runs `pnpm lint`,
   `pnpm exec tsc --noEmit`, and `pnpm test`. It does **not** currently run a
   build step or enforce a coverage floor; adding a coverage gate is optional
   build-out, not a shipped requirement.

## Database tables

None owned — exercises the tables owned by FEAT-01..07 against real infra.

## Events emitted / consumed

None owned — tests assert that producers/consumers behave (outbox publish +
subscriber dedupe via `processed_events`).

## Acceptance criteria

- [ ] `pnpm test` is fully green (0 failing) across all suites.
- [ ] Each public route has a happy path + ≥1 error path; assertions check `error.code`, not message text.
- [ ] Integration suites run against real infra; `fileParallelism: false`; 32-char secret env defaults set in `tests/setup.ts`.
- [ ] Worker/subscriber side effects stay off under `NODE_ENV=test`.
- [ ] Playwright e2e covers the critical flow(s) and passes (`pnpm e2e`).
- [ ] CI (`ci-checking.yml`) gates `pnpm lint` + `pnpm exec tsc --noEmit` + `pnpm test` (no build step / coverage floor enforced today).
- [ ] Lint, typecheck, and tests pass.

## Tasks

<!-- Left for /parse-features to decompose: green the suites, cover net-new code,
     add e2e, wire coverage floors + CI. -->
