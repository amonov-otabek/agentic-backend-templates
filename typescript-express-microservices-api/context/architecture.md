# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for agents — the gates reject violations. Derived from the
`typescript-express-monolith-api` reference, re-shaped as a **microservices** topology
(6 domain services + 1 API gateway, DB-per-service, events-first). Keep it locked.

## Topology in one paragraph

Six standalone Express services — **identity, message, notification, payment, audit,
analytic** — each its own deployable app with its **own Postgres database**, plus one
**API Gateway** that is the single public surface. Clients only ever talk to the
gateway (`/api/v1/*`); the gateway verifies JWTs, injects trusted identity headers,
and proxies by path prefix to the owning service. Services do **not** call each other
synchronously by default — they react to **Kafka domain events** published through a
per-service transactional outbox. A shared workspace package, `packages/shared-contracts`,
is the single source of truth for the response envelope, error codes/i18n keys, event
schemas, and cross-service DTOs.

## Stack

| Layer                 | Technology                                              | Role               |
| --------------------- | ------------------------------------------------------- | ------------------ |
| Runtime               | Node.js ≥ 20 (`node:20-alpine`)                         | server runtime (every service + gateway) |
| Language              | TypeScript 5.3 — strict, ES2022, `module: Node16`       | all source         |
| Web framework         | Express 5                                               | HTTP API (gateway + each service) |
| Gateway proxy         | `http-proxy-middleware` (path-prefix routing)           | gateway → service forwarding |
| Database              | PostgreSQL 16 via `pg` Pool (raw parameterized SQL)     | **one DB per service** |
| Migrations            | numbered forward-only `.sql` files, **per service**, tracked in each DB's `migrations` table | schema |
| Cache / sessions      | Redis 7 via `ioredis`                                   | cache, rate-limit store, ephemeral state |
| Events                | Kafka 3.9 via `kafkajs` + **per-service** transactional outbox | async domain events (primary inter-service comm) |
| Job queue             | RabbitMQ 4.1 via `amqplib`; BullMQ/`bull` on Redis      | background work (message/notification) |
| Validation            | Zod                                                     | input + env validation |
| Auth                  | JWT access+refresh, `bcryptjs`, `otplib` (2FA)          | minted by identity, verified at gateway |
| Logging               | `pino` (+ `pino-pretty` in dev), trace-id bound         | structured logs |
| API docs              | `swagger-jsdoc` + `swagger-ui-express`                  | per-service `/docs` + gateway-aggregated `/api/docs` |
| Integrations          | Stripe (payment), Cloudinary/sharp (identity/message), Nodemailer (message), Twilio (message/notification), PDFKit (payment) | provider, only in the owning service |
| Shared contracts      | `packages/shared-contracts` (pnpm workspace package)    | envelope, ErrorCode, event/DTO Zod schemas |
| Testing               | Vitest (unit/integration + **contract tests**), Supertest | tests |
| Quality               | ESLint + Prettier, Husky + lint-staged                  | lint/format/hooks |
| Build                 | `tsc` + `tsc-alias` (resolves path aliases), per package | compile to `dist/` |

Package manager: **pnpm workspace** is canonical — a single committed `pnpm-lock.yaml`
at the repo root is the only lockfile, CI runs `pnpm -r`, and every service/package is a
workspace member. Use pnpm for all install/run/build commands; do not introduce a
second lockfile or a per-service lockfile.

## Commands

Run from the repo root unless noted. `--filter` selects one workspace package
(`@app/identity-service`, `@app/gateway`, `@app/shared-contracts`, …).

| Action | Command |
| --- | --- |
| Dev — all services + gateway | `pnpm dev` (turbo/`pnpm -r --parallel dev`, each `tsx watch src/server.ts`) |
| Dev — one service | `pnpm --filter @app/identity-service dev` |
| Lint (all) | `pnpm -r lint` |
| Format check | `pnpm -r format:check` |
| Typecheck (all) | `pnpm -r exec tsc --noEmit` |
| Build (native gate, all) | `pnpm -r build` (`tsc` + `tsc-alias`) |
| Build shared-contracts first | `pnpm --filter @app/shared-contracts build` |
| Tests (all) | `pnpm -r test` (vitest run) |
| Contract tests | `pnpm -r test -- contract` (event/DTO schemas vs shared-contracts) |
| Migrate — one service | `pnpm --filter @app/identity-service db:migrate` |
| Migrate — all services | `pnpm -r db:migrate` |
| Seed — one service | `pnpm --filter @app/identity-service db:seed` |
| Start (prod, one service) | `pnpm --filter @app/identity-service start` (`node dist/server.js`) |
| Full dev stack (gateway + 6 services + infra) | `docker compose -f docker/compose/docker-compose.dev.yml up` |
| Infra only (no apps) | `docker compose -f docker/compose/docker-compose.images.yml up` |

Build, `/review` and `/solve` run exactly these — keep them accurate.

## Repo structure

pnpm workspace; each service and the gateway is its own Express + TS app, plus one
shared package.

```
pnpm-workspace.yaml            ← members: gateway, services/*, packages/*
package.json                   ← root scripts (turbo / pnpm -r orchestration)
turbo.json                     ← optional task graph (build depends on shared-contracts)

gateway/                       ← the only public surface
├── src/
│   ├── server.ts              ← buildApp() + start() + graceful shutdown
│   ├── configs/               ← env (Zod), redis, swagger-aggregate, service-registry (prefix → upstream URL)
│   ├── routes/                ← path-prefix proxy mounts under /api/v1
│   ├── auth/                  ← JWT verify (shared secret/JWKS) + identity-header injection
│   ├── middlewares/           ← cors, helmet, rate-limit, request-id/trace-id, error-passthrough, circuit-breaker
│   └── health/                ← aggregated /health (fans out to every service /health/ready)
└── Dockerfile

services/
├── identity-service/          ← owns users, roles, sessions, devices, 2FA, oauth (DB: identity_db)
├── message-service/           ← async email/sms delivery (DB: message_db)
├── notification-service/      ← in-app notifications + preferences (DB: notification_db)
├── payment-service/           ← payments, invoices, Stripe (DB: payment_db)
├── audit-service/             ← audit logs + security alerts (DB: audit_db)
└── analytic-service/          ← analytics events + metrics (DB: analytic_db)

packages/
└── shared-contracts/          ← imported by gateway + all 6 services
    └── src/
        ├── envelope.ts        ← SuccessResponse / ErrorResponse / PaginationMeta
        ├── errors.ts          ← ErrorCode enum + i18n message keys
        ├── events/            ← one Zod schema + payload type per domain event (PascalCase)
        ├── dtos/              ← cross-service DTOs (e.g. UserSummary used by message/analytic)
        └── index.ts

docker/
├── compose/                   ← docker-compose.{dev,images,staging,production}.yml (gateway + 6 services + postgres + redis + kafka + rabbitmq)
├── environments/              ← postgres.env, redis.env, kafka.env, rabbitmq.env
└── images/                    ← postgres/, redis/, kafka/, rabbitmq/, nginx/ (Dockerfile + conf each)
```

### Per-service internal layout (every `services/<name>-service/`)

Mirrors the monolith module shape, but each service is a full app with its own boot,
configs, DB, events, and shared layer. TypeScript path aliases per service (tsconfig):
`@/*`, `@configs/*`, `@modules/*`, `@shared/*`, `@events/*`, `@database/*`.

```
src/
├── server.ts                  ← bootstrap: buildApp() + start() + graceful shutdown + outbox sweeper + subscribers
├── configs/                   ← env (Zod), database (pg Pool — THIS service's DB), redis, kafka, rabbitmq, swagger
├── database/
│   ├── database.ts            ← runMigrations() (idempotent, tracked) for this service's DB
│   ├── migrate.ts / seed.ts   ← runners
│   ├── migrations/*.sql       ← numbered, forward-only — ONLY this service's tables
│   └── seeds/
├── events/                    ← event.service, event.topics, publishers/ (this service's), subscribers/ (events it consumes)
├── queues/                    ← queue.service, queue.names (services that do background work)
├── modules/<name>-module/     ← the domain module (controllers, routes, services, repositories, models, validators, subscribers, queue)
├── routes/index.ts            ← mounts the module router(s) — NO /api/v1 prefix (the gateway owns the public prefix)
└── shared/
    ├── middlewares/           ← identity-header reader (trusts x-user-id/x-roles from gateway), error, not-found, request-id, request-logger
    ├── providers/             ← only what this service needs (e.g. payment → stripe; message → email/sms)
    ├── utils/                 ← logger, readiness, response, transaction, validator, asynchandler, idempotency
    ├── constants/             ← roles, status (errors/codes come from shared-contracts)
    ├── errors/                ← app.error (built on shared-contracts ErrorCode)
    ├── i18n/                  ← translator, locales (keys from shared-contracts)
    ├── outbox/                ← outbox.repository, outbox.sweeper (this service's domain_events)
    ├── cache/                 ← cache.service
    └── types/                 ← api.types (re-export from shared-contracts), express.d.ts, provider.types

Dockerfile                     ← multi-stage: development / builder / production
```

Every file an agent creates must fit this tree; test files follow
**Test structure** below. New top-level folders or a new
service require developer approval first.

## Test structure (HARD)

Every project built from this template uses this exact test layout. Gate 4 fails any change whose test files break any rule below.

```
services/<name>-service/test/
├── main.spec.ts               ← lifecycle: bootstrap, startup, shutdown
├── app.spec.ts                ← HTTP: routes, envelope, global errors
├── setup.ts                   ← self-contained test env for THIS service
├── helpers.ts                 ← this service's fixtures, factories, mocks
├── configs/  database/        ← mirror src/configs, src/database
├── events/  queues/           ← mirror src/events, src/queues
├── modules/<name>-module/     ← mirrors the module
├── shared/                    ← mirrors src/shared
├── contract/                  ← event/DTO schema tests vs shared-contracts
└── e2e/                       ← only in gateway/test/e2e — flows through the gateway
```

Source → spec mapping:

```
services/identity-service/src/server.ts
  → services/identity-service/test/main.spec.ts
services/identity-service/src/modules/auth-module/services/auth.service.ts
  → services/identity-service/test/modules/auth-module/services/auth.service.spec.ts
gateway/src/auth/jwt.ts                  → gateway/test/auth/jwt.spec.ts
packages/shared-contracts/src/events/user-created.ts
  → packages/shared-contracts/test/events/user-created.spec.ts
```

1. **One location only.** Every test file lives under the `test/` folder of its own deployable (`gateway/test/`, `services/<name>-service/test/`, `packages/shared-contracts/test/`) — no repo-root test folder, no spec that imports another service — never next to a source file, never inside a module/feature folder, never in a second test folder.
2. **Fixed root files — nothing else at the root.** `main.spec.ts` covers lifecycle only: bootstrap, startup, graceful shutdown. One per deployable (`packages/shared-contracts` has none — it has no lifecycle). `app.spec.ts` covers HTTP-level behavior only: root API, health, response envelope, global error handling, not-found. One per deployable that serves HTTP. `setup.ts` makes the suite self-contained: test env defaults (`NODE_ENV=test`, 32-char secrets, test DB/Redis URLs), global mocks for external providers, and global before/after hooks — no developer `.env` file is ever required to run tests. Each service's `setup.ts` points at its own `<name>_db` and mocks its peers. `helpers.ts` holds shared fixtures, factories, request builders and mocks — no assertions. Besides these four, the root holds only mirrored folders and `e2e/`.
3. **Mirror the source tree.** Every other spec sits at the path of the file it tests: same folder names, same file name, plus the `.spec.ts` suffix (`*.test.ts` is not used).
4. **One spec per source file.** Moving or renaming a source file moves or renames its spec in the same change.
5. **No catch-all spec.** Logic shared across the app is tested at the mirrored path of the file that owns it — never in a "global" / "misc" / "utils" spec.
6. **Specs import only source code and the helpers file** — never another spec, never a fixture defined inside another spec.
7. **End-to-end tests** live only in `gateway/test/e2e/`, named `<flow>.e2e-spec.ts`. Contract tests live only in `<app>/test/contract/`. Unit/integration specs never go there; the e2e folder may hold one `helpers` file of its own (route/bridge mocks, launch fixtures).
8. **Runner config follows the folder.** Each app's `vitest.config.ts`: include `test/**/*.spec.ts` (excluding `e2e/`), `setupFiles: ['test/setup.ts']`; coverage measures that app's `src/`. If the config disagrees with this section, fix the config in the same change.
9. **Same tree in every template.** The root file names (`main`, `app`, `setup`, `helpers`, `e2e/`) are identical across all stacks, so a developer moving between a TS and a Python API finds the same layout. A change to this rule is applied to every template at once.
10. **Legacy layout is drift, not precedent.** If existing code or a feature spec places tests elsewhere (e.g. a module's own `tests/` folder or `*.test.ts` files), new and modified tests still follow this section; moving the old ones is its own change — surface the drift to the developer, never silently mass-move files.

## Boundary rules (HARD)

1. **DB-per-service.** Each service connects only to its **own** Postgres database.
   No shared DB, no cross-service foreign keys, no querying another service's tables.
   Identity owns `users`; every other service stores `user_id` (and other IDs) as bare
   references — never joins across service boundaries.
2. **No cross-service imports.** A service never imports another service's code
   (repositories, services, models). The *only* shared code is `packages/shared-contracts`.
3. **Events-first (locked).** Cross-domain reactions go through Kafka domain events via
   the per-service outbox — not synchronous calls. Synchronous service-to-service calls
   are allowed only where unavoidable, and then only through the gateway or a direct
   call wrapped in a **circuit breaker + timeout**; each one needs developer sign-off.
4. **Gateway is the only public surface.** Services are not exposed publicly. Clients hit
   `/api/v1/*` on the gateway; the gateway routes by path prefix to the owning service.
   Services trust the gateway's injected identity headers and re-check critical permissions.
5. Controllers stay thin — parse, validate, delegate, respond. No business logic.
6. Business logic lives in services; **all SQL lives in repositories** (raw parameterized
   `pool.query`, never string-built). No raw DB rows returned to clients — map via the envelope.
7. Never mutate data structures — return new objects (immutability everywhere).
8. Multi-write operations run inside a transaction (`shared/utils/transaction.ts`);
   the outbox insert participates in that same transaction.

## Inter-service communication

Pick the lightest mechanism that fits; synchronous calls are the last resort.

| Need | Use | Why |
| --- | --- | --- |
| "Something happened" others may react to | **Kafka** domain event (via the outbox) | broadcast pub/sub, replayable log, many independent consumers |
| "Do this background work" one worker handles | **RabbitMQ** job queue | competing consumers, acks/retries/priority/delay/dead-letter |
| Client → system (north-south) | **HTTP/REST** through the gateway | browsers/mobile/desktop speak REST; one public surface |
| Service → service, needs an answer now (east-west) | **HTTP/REST** (default) | simple, debuggable; wrap in a circuit breaker + timeout |

- **Default sync transport is REST/JSON. The template ships REST only.**
- **gRPC is NOT used in the current template.** It is recorded here only as a planned
  option the **project owner may add later** for hot, high-frequency, latency-sensitive
  east-west calls (typed `.proto` contracts, binary, streaming). Until the owner opts in,
  do not introduce gRPC — keep every synchronous call REST.
- **Prefer a local read-model over a sync read.** Rather than calling another service at
  request time for data it owns, cache what you need from its Kafka events into your own DB
  (e.g. analytic/audit keep `user_id` + minimal user fields from `UserSignedUp`/`RoleAssigned`).
  This removes the runtime dependency entirely — the microservices win, and avoids the
  "distributed monolith" trap of chatty sync calls.
- **Cross-service transactions** use a **choreographed saga** (events + outbox, with a
  compensating event on failure); reserve an orchestrated saga for complex multi-step flows.

## Cross-cutting invariants

- **Response envelope** (`packages/shared-contracts`):
  - success: `{ success: true, data, meta? }`
  - error: `{ success: false, error: { code, message, fields? } }`
  - paginated: `data` is the items array, `meta: { page, limit, total, totalPages }`
  - Identical across gateway and all services; the gateway passes error envelopes
    through unchanged (no re-wrapping).
- **Env validated at boot** with Zod (`configs/env.ts`) in every service and the gateway;
  invalid env → `process.exit(1)`.
- **Secrets ≥ 32 chars** (JWT access/refresh, session token). The gateway and identity
  share the JWT verification secret (or identity exposes JWKS); enforced by the schema.
- **Per-service migrations** numbered, forward-only, idempotent; `uuid_generate_v4()` PKs;
  `TIMESTAMPTZ` timestamps; soft deletes via `deleted_at`. A service migrates only its own DB.
- **Outbox + idempotency per service.** Publishers write domain events into this service's
  `domain_events` inside the caller's transaction; the sweeper publishes to Kafka.
  Consumers dedupe via this service's `processed_events` table. Each service uses a
  **distinct Kafka consumer `groupId`** per subscriber.
- **Trace-id propagation.** The gateway assigns `x-request-id` / `x-trace-id` on ingress,
  forwards it to the upstream service, and binds it to `pino` logs; services propagate it
  into published events so a flow is traceable end to end.
- **Health endpoints.** Each service exposes `/health` + `/health/live` (liveness) and
  `/health/ready` (probes its Postgres/Redis/Kafka/RabbitMQ, 503 if any is down). The
  gateway exposes an **aggregated** `/health` that fans out to every service's `/health/ready`.
- **Graceful shutdown** drains HTTP server → outbox sweeper → Kafka consumers → pg pool →
  redis, with a 15s force-exit guard, in every service.
- All user-facing strings go through i18n (keys in shared-contracts, resolved in each service).
- **Docker networking — connect by service name, never `localhost`.** In dev (and every
  Compose environment) the gateway, all services, and infra join **one shared Docker
  network**, and each container addresses the others by its **Compose service name** as the
  hostname — e.g. `DATABASE_URL=postgresql://…@postgres:5432/<db>`, `REDIS_URL=redis://redis:6379`,
  `KAFKA_BROKERS=kafka:9092` (internal listener), `RABBITMQ_URL=amqp://rabbitmq:5672`, and
  service-to-service URLs like `http://identity-service:3001`. `localhost`/`127.0.0.1` resolves
  to the *same* container, so it is never used for cross-container connections. The Compose file
  declares the shared network and attaches every container (gateway, 6 services, postgres, redis,
  kafka, rabbitmq) to it.

## Decisions log

Locked decisions agents must not re-litigate.

- **DB-per-service** — each service owns its database; no shared schema, no cross-service
  FKs or joins. Other services hold bare `user_id`/reference IDs only.
- **Events-first** — Kafka domain events (via per-service outbox) are the primary
  inter-service communication. Synchronous calls are the exception, gated by circuit
  breakers/timeouts and developer sign-off.
- **Gateway-centralized auth** — identity mints JWTs; the gateway verifies them once and
  injects trusted `x-user-id` / `x-roles` headers. Services re-check critical permissions.
- **shared-contracts package** — the envelope, error codes/i18n keys, event schemas, and
  cross-service DTOs live in one workspace package imported everywhere. No hand-duplicated contracts.
- **Outbox + idempotency per service** — events commit atomically with state changes;
  consumers dedupe via `processed_events`.
- **Trace-id propagation** — request/trace IDs flow gateway → service → event for end-to-end tracing.
- **Raw SQL over ORM** — repositories use `pg` with parameterized queries; no ORM.
- **Sync transport = REST (gRPC deferred)** — synchronous east-west calls use HTTP/REST
  today; gRPC is a documented future option for the project owner to add on hot paths, not
  shipped in the current template.
- **Docker network by service name** — containers talk over a shared Compose network using
  service names as hostnames; `localhost` is never used for cross-container links.
