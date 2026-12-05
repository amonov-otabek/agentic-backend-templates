# Feature 04 — Analytic Service

- Feature ID: FEAT-04
- Status: todo
- Depends on: FEAT-01 (setup + shared-contracts), FEAT-02 (api-gateway), FEAT-03 (identity-service). Runtime: consumes payment events once FEAT-06 (payment-service) exists — dormant until then.
- App: `express-microservices-api`

> Standalone Express service `services/analytic-service/` with its **own** Postgres
> database (`analytic_db`), its own transactional outbox (`domain_events`) and
> idempotency table (`processed_events`). Reachable by clients **only through the
> gateway** at `/api/v1/analytics/*`. It reacts to identity and payment domain
> events via Kafka; it never queries another service's database.

## Goal

Own the analytics event pipeline, daily metric rollups, and the admin dashboard +
reports (DAU/MAU). Ingest analytics events (directly and from domain events), roll
them into daily metrics, and serve an `admin`-gated dashboard and reports — all
behind the gateway, with DB-per-service isolation.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] All six routes work through the gateway under `/api/v1/analytics/*`; the service
      mounts them with no `/api/v1` prefix and trusts gateway-injected identity headers.
- [ ] `POST /analytics/events` ingests an event for the authenticated caller; raw `x-user-id`
      / `x-roles` supplied by a client (not the gateway) are stripped/ignored.
- [ ] `GET /analytics/events`, `/metrics`, `/dashboard`, `/reports/dau`, `/reports/mau`
      are `admin`-only (role re-checked against forwarded roles); list endpoints paginate.
- [ ] `user.events` and `payment.events` subscribers populate `analytics_events`; the
      `analytics:daily-rollup` cron (01:00) populates `analytics_metrics`.
- [ ] DAU/MAU + dashboard return correct numbers for the data that exists (e.g. identity
      signups, payment confirmations).
- [ ] `AccountDeleted` purges this service's `user_id` references.
- [ ] All SQL lives in repositories (raw parameterized `pool.query`); no service reads
      another service's DB or imports another service's code (only shared-contracts).
- [ ] Responses use the shared envelope (`{success,data,meta?}` / `{success:false,error}`);
      errors are i18n-localized by `ErrorCode`; the gateway forwards envelopes unchanged.
- [ ] Subscribers dedupe via `processed_events` (distinct `groupId` per subscriber);
      inbound payloads validated against shared-contracts schemas before any write;
      consume errors are logged, not swallowed.
- [ ] `domain_events` outbox + sweeper and `processed_events` exist in `analytic_db`;
      multi-write paths run in a transaction.
- [ ] `/health/ready` probes this service's Postgres/Redis/Kafka and 503s if any is down.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Events consumed / published

- Consumed (via this service's Kafka subscribers + idempotency):
  - From `user.events` (publisher: identity-service): `UserSignedUp`, `UserLoggedIn`,
    `PasswordChanged`, `AccountDeleted`.
  - From `payment.events` (publisher: payment-service): `PaymentConfirmed`,
    `PaymentRefunded`.
- Published: none. (No outbox publishers in this service yet; the `domain_events` +
  outbox sweeper plumbing still ships so future analytic events can be emitted.)

### Database tables (this service owns — `analytic_db` only)

- `analytics_events` — id (uuid PK), user_id (uuid, bare reference — no FK), name,
  type (signup/signin/reset_password/update_profile/payment_confirmed/payment_refunded),
  properties (jsonb), metadata (jsonb), created_at (timestamptz), updated_at (timestamptz).
- `analytics_metrics` — id (uuid PK), name (enum of `count_*` metrics), value (integer),
  dimensions (jsonb), period (daily/weekly/monthly), period_at (timestamptz),
  created_at (timestamptz), updated_at (timestamptz).
- `domain_events` — transactional outbox (this service's), swept to Kafka.
- `processed_events` — consumer idempotency ledger (this service's), keyed by
  event id + subscriber `groupId`.

## Notes

### Scope

#### Gateway-exposed endpoints (gateway prefix `/api/v1/analytics` → analytic-service)

- `POST /api/v1/analytics/events` — ingest an analytics event (authenticated user).
- `GET  /api/v1/analytics/events` — query raw events, paginated + filterable (`admin`).
- `GET  /api/v1/analytics/metrics` — query rolled-up metrics, paginated + filterable (`admin`).
- `GET  /api/v1/analytics/dashboard` — dashboard aggregate (`admin`).
- `GET  /api/v1/analytics/reports/dau` — daily active users report (`admin`).
- `GET  /api/v1/analytics/reports/mau` — monthly active users report (`admin`).

Routes are mounted in `routes/index.ts` with **no** `/api/v1` prefix — the gateway
owns the public prefix and proxies by path. The service reads `x-user-id` / `x-roles`
injected by the gateway (it does not re-verify the raw JWT) and re-checks the `admin`
role on dashboard/report/query endpoints.

#### Internal (not gateway-exposed)

- Kafka subscribers (`events/subscribers/`) — one per consumed topic, each with a
  **distinct consumer `groupId`**, deduping via this service's `processed_events`:
  - `user.events` subscriber: `UserSignedUp`→`signup`, `UserLoggedIn`→`signin`,
    `PasswordChanged`→`reset_password`; `AccountDeleted`→purge this service's
    `user_id` references.
  - `payment.events` subscriber: `PaymentConfirmed`→`payment_confirmed`,
    `PaymentRefunded`→`payment_refunded`.
  - Inbound payloads validated against their `packages/shared-contracts/events/`
    schema **before** any write; consume errors are logged, never swallowed.
- Daily rollup as a **cron job** (`jobs/analytic.jobs.ts`, schedule `0 1 * * *` /
  01:00, job name `analytics:daily-rollup`) via `services/rollup.service`,
  pre-aggregating yesterday's `analytics_events` into `analytics_metrics`. No
  `queue/` directory — the rollup is cron-driven, not queue-driven.
- `/health`, `/health/live`, `/health/ready` (ready probes this service's Postgres,
  Redis, Kafka) — infra, not in the endpoint registry.

#### Out of scope

- Project-specific dashboards/funnels — added per project once the domain events that
  feed them exist.
- Cross-service joins or reading identity/payment tables — forbidden (DB-per-service);
  metrics are computed only from this service's own `analytics_events`.

### Build breakdown (from the original spec)

#### TASK-04-1 — analytic-service scaffold + DB-per-service
- Depends on: none
- Files: `services/analytic-service/src/server.ts`, `services/analytic-service/src/configs/{env,database,redis,kafka,swagger}.ts`, `services/analytic-service/src/database/{database.ts,migrate.ts,seed.ts}`, `services/analytic-service/package.json`, `services/analytic-service/tsconfig.json`, `services/analytic-service/Dockerfile`
- Acceptance:
  - [ ] Bootable Express app (`buildApp()` + `start()` + graceful shutdown) wired into the pnpm workspace as `@app/analytic-service`, connecting only to `analytic_db`.
  - [ ] Env validated at boot with Zod; invalid env → `process.exit(1)`; reuses shared-contracts for envelope/ErrorCode.
  - [ ] Health endpoints `/health`, `/health/live`, `/health/ready` (ready probes Postgres/Redis/Kafka).

#### TASK-04-2 — migrations + outbox/idempotency tables
- Depends on: TASK-04-1
- Files: `services/analytic-service/src/database/migrations/001_analytics_events.sql`, `services/analytic-service/src/database/migrations/002_analytics_metrics.sql`, `services/analytic-service/src/database/migrations/003_outbox_processed_events.sql`, `services/analytic-service/src/shared/outbox/{outbox.repository.ts,outbox.sweeper.ts}`
- Acceptance:
  - [ ] Numbered, forward-only, idempotent migrations create `analytics_events`, `analytics_metrics`, `domain_events`, `processed_events` in `analytic_db` (uuid PKs, TIMESTAMPTZ).
  - [ ] Outbox repository + sweeper publish `domain_events` to Kafka; idempotency keyed by event id + subscriber groupId.

#### TASK-04-3 — module: models, repositories, services
- Depends on: TASK-04-2
- Files: `services/analytic-service/src/modules/analytic-module/models/*.ts`, `services/analytic-service/src/modules/analytic-module/repositories/{event.repository.ts,metric.repository.ts}`, `services/analytic-service/src/modules/analytic-module/services/{event.service.ts,metric.service.ts,rollup.service.ts,report.service.ts,dashboard.service.ts}`, `services/analytic-service/src/modules/analytic-module/validators/*.ts`
- Acceptance:
  - [ ] Models define `analytics_events` / `analytics_metrics` with entity-prefixed fields; repositories hold all raw parameterized SQL with column aliasing.
  - [ ] Services compute event ingest, metric queries, DAU/MAU, dashboard aggregate, and the rollup; Zod validators cover every input surface.
  - [ ] Returned objects are new (immutable); no raw DB rows leave the service un-enveloped.

#### TASK-04-4 — controllers + routes (gateway-exposed)
- Depends on: TASK-04-3
- Files: `services/analytic-service/src/modules/analytic-module/controllers/{analytics.controller.ts,dashboard.controller.ts,report.controller.ts}`, `services/analytic-service/src/modules/analytic-module/routes/*.ts`, `services/analytic-service/src/routes/index.ts`, `services/analytic-service/src/shared/middlewares/identity-header.ts`
- Acceptance:
  - [ ] Routes mounted without `/api/v1` prefix; controllers stay thin (parse, validate, delegate, respond) and use envelope helpers.
  - [ ] Identity-header middleware reads `x-user-id`/`x-roles` into `req.user` and strips any client-supplied copies; dashboard/report/query routes re-check `admin`.
  - [ ] Endpoint registry row(s) added for each `/api/v1/analytics/*` path.

#### TASK-04-5 — Kafka subscribers + idempotency
- Depends on: TASK-04-3
- Files: `services/analytic-service/src/events/{event.service.ts,event.topics.ts}`, `services/analytic-service/src/events/subscribers/{user-events.subscriber.ts,payment-events.subscriber.ts}`, `services/analytic-service/src/shared/utils/idempotency.ts`
- Acceptance:
  - [ ] `user.events` subscriber maps `UserSignedUp`/`UserLoggedIn`/`PasswordChanged` to event types and handles `AccountDeleted` purge; `payment.events` subscriber maps `PaymentConfirmed`/`PaymentRefunded`.
  - [ ] Each subscriber uses a distinct consumer `groupId`, validates payloads against shared-contracts schemas before writes, and dedupes via `processed_events`.
  - [ ] Consume errors are logged with context, never swallowed.

#### TASK-04-6 — daily rollup cron
- Depends on: TASK-04-3
- Files: `services/analytic-service/src/jobs/analytic.jobs.ts`
- Acceptance:
  - [ ] Cron `analytics:daily-rollup` (`0 1 * * *`) aggregates yesterday's `analytics_events` into `analytics_metrics` via `rollup.service`; disabled under `NODE_ENV=test`.

#### TASK-04-7 — tests
- Depends on: TASK-04-4, TASK-04-5, TASK-04-6
- Files: `services/analytic-service/test/modules/analytic-module/**/*.spec.ts` (mirrors `src/modules/analytic-module/`)
- Acceptance:
  - [ ] Integration tests cover ingest, admin-gated queries/dashboard/reports, subscriber ingestion + dedupe, and rollup correctness; assert on `error.code` not message text.
  - [ ] Lint, typecheck, native build, and tests pass.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
