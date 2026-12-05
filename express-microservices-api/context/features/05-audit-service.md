# Feature 05 — Audit Service

- Feature ID: FEAT-05
- Status: todo
- Depends on: FEAT-01 (setup + shared-contracts), FEAT-02 (api-gateway), FEAT-03 (identity-service). Runtime: also consumes payment events once FEAT-06 (payment-service) exists — dormant until then.
- App: `express-microservices-api`

> Standalone Express service `services/audit-service/` with its **own** Postgres
> database (`audit_db`), its own transactional outbox (`domain_events`) and
> idempotency table (`processed_events`). Reachable by clients **only through the
> gateway** at `/api/v1/audit/*`. It reacts to sensitive identity and payment domain
> events via Kafka; it never queries another service's database.

## Goal

Own the immutable audit trail and security alerts. Record sensitive actions (role
changes, account lifecycle, payment refunds) as append-only, tamper-evident rows,
and give `admin` a filterable viewer plus an alert workflow — all behind the gateway,
with DB-per-service isolation.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] All three routes work through the gateway under `/api/v1/audit*`; the service mounts
      them with no `/api/v1` prefix and trusts gateway-injected identity headers.
- [ ] Every route is `admin`-only (role re-checked against forwarded roles); raw client-supplied
      `x-user-id`/`x-roles` are stripped/ignored.
- [ ] `audit_logs` is append-only — rows are never UPDATEd or DELETEd (verified by repository
      surface and test).
- [ ] `GET /api/v1/audit` returns a filterable, paginated log; `GET /api/v1/audit/alerts`
      lists alerts; `PATCH /api/v1/audit/alerts/:id/resolve` sets `resolved_at`.
- [ ] `user.events` and `payment.events` subscribers consume the listed sensitive events,
      append audit rows, and raise a `security_alerts` row on `LoginRateLimited`.
- [ ] All SQL lives in repositories (raw parameterized `pool.query`); no service reads
      another service's DB or imports another service's code (only shared-contracts).
- [ ] Responses use the shared envelope (`{success,data,meta?}` / `{success:false,error}`);
      errors are i18n-localized by `ErrorCode`; the gateway forwards envelopes unchanged.
- [ ] Subscribers dedupe via `processed_events` (distinct `groupId` per subscriber);
      inbound payloads validated against shared-contracts schemas before any write;
      consume errors are logged, not swallowed.
- [ ] `domain_events` outbox + sweeper and `processed_events` exist in `audit_db`;
      multi-write paths run in a transaction.
- [ ] `/health/ready` probes this service's Postgres/Redis/Kafka and 503s if any is down.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Events consumed / published

- Consumed (via this service's Kafka subscribers + idempotency):
  - From `user.events` (publisher: identity-service): `RoleAssigned`, `RolePromoted`,
    `RoleRevoked`, `StaffAccountCreated`, `InitialPasswordSet`,
    `AccountClosureRequested`, `AccountClosureCancelled`, `AccountDeleted`,
    `UserLoggedIn`, `UserLoggedOut`, `LoginRateLimited`.
  - From `payment.events` (publisher: payment-service): `PaymentConfirmed`,
    `PaymentRefunded`.
- Published: none. (No outbox publishers in this service yet; the `domain_events` +
  outbox sweeper plumbing still ships so future audit events can be emitted.)

### Database tables (this service owns — `audit_db` only)

- `audit_logs` — id (uuid PK), actor_id (uuid, bare reference — no FK), action,
  entity_type, entity_id, metadata (jsonb), ip, created_at (timestamptz)
  **(immutable — INSERT-only; never UPDATE/DELETE)**.
- `security_alerts` — id (uuid PK), type, subject_id (uuid, bare reference),
  severity, details (jsonb), resolved_at (timestamptz, nullable),
  created_at (timestamptz).
- `domain_events` — transactional outbox (this service's), swept to Kafka.
- `processed_events` — consumer idempotency ledger (this service's), keyed by
  event id + subscriber `groupId`.

## Notes

### Scope

#### Gateway-exposed endpoints (gateway prefix `/api/v1/audit` → audit-service)

- `GET   /api/v1/audit` — audit-log viewer, paginated + filterable (actor, action,
  entity, date range) (`admin`).
- `GET   /api/v1/audit/alerts` — list security alerts, paginated + filterable
  (type, severity, resolved) (`admin`).
- `PATCH /api/v1/audit/alerts/:id/resolve` — resolve a security alert (`admin`).

Routes are mounted in `routes/index.ts` with **no** `/api/v1` prefix — the gateway
owns the public prefix and proxies by path. The service reads `x-user-id` / `x-roles`
injected by the gateway (it does not re-verify the raw JWT) and re-checks the `admin`
role on every route.

#### Internal (not gateway-exposed)

- Append-only audit-log writes — `audit_logs` rows are INSERT-only; the service never
  issues UPDATE or DELETE against them.
- Kafka subscribers (`events/subscribers/`) — one per consumed topic, each with a
  **distinct consumer `groupId`**, deduping via this service's `processed_events`:
  - `user.events` subscriber appends audit rows for sensitive identity/account events
    (`RoleAssigned`, `RolePromoted`, `RoleRevoked`, `StaffAccountCreated`,
    `InitialPasswordSet`, `AccountClosureRequested`, `AccountClosureCancelled`,
    `AccountDeleted`, `UserLoggedIn`, `UserLoggedOut`) and raises a `security_alerts`
    row for `LoginRateLimited`.
  - `payment.events` subscriber appends audit rows for `PaymentConfirmed` and
    `PaymentRefunded` (refunds flagged for review).
  - Inbound payloads validated against their `packages/shared-contracts/events/`
    schema **before** any write; consume errors are logged, never swallowed.
- `/health`, `/health/live`, `/health/ready` (ready probes this service's Postgres,
  Redis, Kafka) — infra, not in the endpoint registry.

#### Out of scope

- Project-specific alert rules and retention policies — added per project.
- Cross-service joins or reading identity/payment tables — forbidden (DB-per-service);
  audit rows store bare `actor_id` / `subject_id` references only.

### Build breakdown (from the original spec)

#### TASK-05-1 — audit-service scaffold + DB-per-service
- Depends on: none
- Files: `services/audit-service/src/server.ts`, `services/audit-service/src/configs/{env,database,redis,kafka,swagger}.ts`, `services/audit-service/src/database/{database.ts,migrate.ts,seed.ts}`, `services/audit-service/package.json`, `services/audit-service/tsconfig.json`, `services/audit-service/Dockerfile`
- Acceptance:
  - [ ] Bootable Express app (`buildApp()` + `start()` + graceful shutdown) wired into the pnpm workspace as `@app/audit-service`, connecting only to `audit_db`.
  - [ ] Env validated at boot with Zod; invalid env → `process.exit(1)`; reuses shared-contracts for envelope/ErrorCode.
  - [ ] Health endpoints `/health`, `/health/live`, `/health/ready` (ready probes Postgres/Redis/Kafka).

#### TASK-05-2 — migrations + outbox/idempotency tables
- Depends on: TASK-05-1
- Files: `services/audit-service/src/database/migrations/001_audit_logs.sql`, `services/audit-service/src/database/migrations/002_security_alerts.sql`, `services/audit-service/src/database/migrations/003_outbox_processed_events.sql`, `services/audit-service/src/shared/outbox/{outbox.repository.ts,outbox.sweeper.ts}`
- Acceptance:
  - [ ] Numbered, forward-only, idempotent migrations create `audit_logs` (append-only), `security_alerts`, `domain_events`, `processed_events` in `audit_db` (uuid PKs, TIMESTAMPTZ).
  - [ ] Outbox repository + sweeper publish `domain_events` to Kafka; idempotency keyed by event id + subscriber groupId.

#### TASK-05-3 — module: models, repositories, services
- Depends on: TASK-05-2
- Files: `services/audit-service/src/modules/audit-module/models/*.ts`, `services/audit-service/src/modules/audit-module/repositories/{audit.repository.ts,alert.repository.ts}`, `services/audit-service/src/modules/audit-module/services/{audit.service.ts,alert.service.ts}`, `services/audit-service/src/modules/audit-module/validators/*.ts`
- Acceptance:
  - [ ] Models define `audit_logs` / `security_alerts` with entity-prefixed fields; repositories hold all raw parameterized SQL with column aliasing.
  - [ ] `audit.repository` exposes INSERT + paginated/filterable SELECT only — no UPDATE/DELETE on `audit_logs`; `alert.repository` supports list, filter, and resolve.
  - [ ] Zod validators cover list filters and the resolve input; returned objects are new (immutable); no raw rows leave un-enveloped.

#### TASK-05-4 — controllers + routes (gateway-exposed)
- Depends on: TASK-05-3
- Files: `services/audit-service/src/modules/audit-module/controllers/{audit.controller.ts,alert.controller.ts}`, `services/audit-service/src/modules/audit-module/routes/*.ts`, `services/audit-service/src/routes/index.ts`, `services/audit-service/src/shared/middlewares/identity-header.ts`
- Acceptance:
  - [ ] Routes mounted without `/api/v1` prefix; controllers stay thin (parse, validate, delegate, respond) and use envelope helpers.
  - [ ] Identity-header middleware reads `x-user-id`/`x-roles` into `req.user`, strips client-supplied copies, and every route re-checks `admin`.
  - [ ] Endpoint registry rows added for `/api/v1/audit`, `/api/v1/audit/alerts`, `PATCH /api/v1/audit/alerts/:id/resolve`.

#### TASK-05-5 — Kafka subscribers + idempotency
- Depends on: TASK-05-3
- Files: `services/audit-service/src/events/{event.service.ts,event.topics.ts}`, `services/audit-service/src/events/subscribers/{user-events.subscriber.ts,payment-events.subscriber.ts}`, `services/audit-service/src/shared/utils/idempotency.ts`
- Acceptance:
  - [ ] `user.events` subscriber appends audit rows for the listed sensitive identity/account events and raises a `security_alerts` row on `LoginRateLimited`; `payment.events` subscriber appends rows for `PaymentConfirmed`/`PaymentRefunded`.
  - [ ] Each subscriber uses a distinct consumer `groupId`, validates payloads against shared-contracts schemas before writes, and dedupes via `processed_events`.
  - [ ] Consume errors are logged with context, never swallowed.

#### TASK-05-6 — tests
- Depends on: TASK-05-4, TASK-05-5
- Files: `services/audit-service/test/modules/audit-module/**/*.spec.ts` (mirrors `src/modules/audit-module/`)
- Acceptance:
  - [ ] Integration tests cover admin-gated viewer + filters, alert list + resolve, subscriber ingestion + dedupe, and the append-only guarantee (no UPDATE/DELETE path on `audit_logs`); assert on `error.code` not message text.
  - [ ] Lint, typecheck, native build, and tests pass.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
