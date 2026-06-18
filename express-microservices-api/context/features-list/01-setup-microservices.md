# Feature 01 — Microservices Setup & Scaffold

- Feature ID: FEAT-01
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: none (this is the foundation — every other feature depends on it)

> Source of truth for the monorepo scaffold. `/parse-features 01` turns the
> `## Tasks` note below into `context/tasks-list/01-setup-microservices-tasks.md`.
> No domain service may start until this feature builds and boots green.
>
> Kit note: this is a kit-only template — the pipeline BUILDS this scaffold from
> the spec. This document defines the pnpm-workspace monorepo (shared-contracts +
> 6 services + gateway), the per-service skeleton, and the dev infra so the whole
> fleet stands up and proves it boots clean before any domain logic is written.

## Goal

Stand up the API as a runnable **pnpm-workspace monorepo**: one
`packages/shared-contracts` package (the single source of truth for the response
envelope, error codes/i18n keys, Kafka event schemas, and cross-service DTOs),
six standalone Express services each with their **own** Postgres database, and one
API-gateway skeleton — all wired to shared dev infra (Postgres, Redis, Kafka,
RabbitMQ). This is the first thing proven runnable — not a domain service.

## Stack (locked — from `context/architecture.md`)

| Layer            | Technology                                                              | Role                     |
| ---------------- | ---------------------------------------------------------------------- | ------------------------ |
| Runtime          | Node.js ≥ 20 (`node:20-alpine`)                                        | every service + gateway  |
| Language         | TypeScript 5.3 — strict, ES2022, `module: Node16`                      | all source               |
| Web framework    | Express 5                                                              | HTTP API (gateway + each service) |
| Database         | PostgreSQL 16 via `pg` Pool (raw parameterized SQL)                    | **one DB per service**   |
| Migrations       | numbered forward-only `.sql` files, **per service**, in each DB's `migrations` table | schema    |
| Cache            | Redis 7 via `ioredis`                                                  | cache, rate-limit, state |
| Events           | Kafka 3.9 via `kafkajs` + **per-service** transactional outbox        | async domain events      |
| Job queue        | RabbitMQ 4.1 via `amqplib`; BullMQ / `bull` on Redis                  | background work          |
| Validation       | Zod                                                                    | input + env validation   |
| Auth             | JWT access+refresh, `bcryptjs`, `otplib` (2FA)                        | minted by identity       |
| Logging          | `pino` (+ `pino-pretty` in dev), trace-id bound                       | structured logs          |
| API docs         | `swagger-jsdoc` + `swagger-ui-express`                                | per-service `/docs`      |
| Shared contracts | `packages/shared-contracts` (pnpm workspace package)                  | envelope, ErrorCode, events, DTOs |
| Testing          | Vitest (unit/integration + contract), Supertest                      | tests                    |
| Quality          | ESLint + Prettier, Husky + lint-staged                               | lint/format/hooks        |
| Build            | `tsc` + `tsc-alias` (resolves path aliases), per package             | compile to `dist/`       |

Package manager: **pnpm workspace** is canonical — a single committed
`pnpm-lock.yaml` at the repo root is the only lockfile; CI runs `pnpm -r`; every
service/package is a workspace member. Per-service path aliases (tsconfig):
`@/*`, `@configs/*`, `@modules/*`, `@shared/*`, `@events/*`, `@database/*`.
Services import contracts as `@app/shared-contracts`.

## Folder structure (HARD CONTRACT — see `context/architecture.md`)

```
pnpm-workspace.yaml            ← members: gateway, services/*, packages/*
package.json                   ← root scripts (turbo / pnpm -r orchestration)
turbo.json                     ← task graph (build depends on shared-contracts)
pnpm-lock.yaml                 ← the only lockfile

packages/shared-contracts/src/
├── envelope.ts                ← SuccessResponse / ErrorResponse / PaginationMeta
├── errors.ts                  ← ErrorCode enum + i18n message keys
├── events/                    ← one Zod schema + payload type per domain event (PascalCase)
├── dtos/                      ← cross-service DTOs (e.g. UserSummary)
└── index.ts

gateway/                       ← public surface skeleton (FEAT-02 fills routing)
└── src/{server.ts,configs/,routes/,auth/,middlewares/,health/}

services/<name>-service/src/   ← identity, message, notification, payment, audit, analytic
├── server.ts                  ← buildApp() + start() + graceful shutdown + outbox sweeper + subscribers
├── configs/                   ← env (Zod), database (THIS service's pg Pool), redis, kafka, rabbitmq, swagger
├── database/                  ← database.ts (runMigrations), migrate.ts, seed.ts, migrations/*.sql, seeds/
├── events/                    ← event.service, event.topics, publishers/, subscribers/
├── queues/                    ← queue.service, queue.names
├── modules/<name>-module/     ← domain module (empty skeleton at setup)
├── routes/index.ts            ← mounts module routers BARE (no /api/v1 — the gateway owns it)
└── shared/                    ← middlewares, providers, utils, constants, errors, i18n, outbox, cache, types

docker/{compose,environments,images}   ← compose.{dev,images,staging,production}.yml + per-svc images
scripts/{deploy,health,rollback,smoke}.sh
```

## Scope

- **pnpm workspace:** `pnpm-workspace.yaml` lists `gateway`, `services/*`,
  `packages/*`; one root `pnpm-lock.yaml`; root `package.json` orchestrates via
  `pnpm -r` / turbo (`turbo.json` makes every package's `build` depend on
  `@app/shared-contracts#build`). `pnpm install` resolves the whole tree.
- **`packages/shared-contracts`:** the single source of truth — `envelope.ts`
  (`SuccessResponse` / `ErrorResponse` / `PaginationMeta`), `errors.ts`
  (`ErrorCode` enum + i18n message keys), `events/` (one PascalCase Zod schema +
  payload type per domain event, with an event-name → schema lookup), and `dtos/`
  (cross-service DTOs). Builds first; imported by the gateway and all 6 services as
  `@app/shared-contracts`. No contract is hand-duplicated in a service.
- **Per-service skeleton (×6):** each service is a standalone Express 5 app with
  its own `server.ts` (`buildApp()` + `start()` + graceful shutdown), env via Zod
  (fail-fast `process.exit(1)`; secrets ≥ 32 chars), a `pg` Pool to its **OWN**
  database (`identity_db`, `message_db`, `notification_db`, `payment_db`,
  `audit_db`, `analytic_db`) honoring `DB_POOL_MIN`/`DB_POOL_MAX`, a numbered
  forward-only migration runner (`runMigrations()` — idempotent, `uuid-ossp` ext +
  tracked `migrations` table), a `kafkajs` client with a **per-service** consumer
  `groupId`, and the outbox plumbing (`shared/outbox/outbox.sweeper.ts`).
- **Health endpoints (every service):** `GET /health` + `GET /health/live`
  (liveness) and `GET /health/ready` (readiness probes this service's Postgres /
  Redis / Kafka / RabbitMQ; 503 if any dependency is down).
- **Gateway skeleton:** standalone Express app with `server.ts`, env (Zod),
  middleware slots (cors, helmet, rate-limit, request-id/trace-id, error
  passthrough), an empty `service-registry` config, and an aggregated `/health`
  stub. No DB of its own. Routing + central auth are FEAT-02.
- **Dev infra (Docker Compose):** `docker/compose/docker-compose.dev.yml` brings
  up the gateway + 6 services + Postgres (with **DB-per-service** — six databases
  created on init) + Redis + Kafka + RabbitMQ; `docker-compose.images.yml` brings
  up infra only. Per-service images under `docker/images/`; env under
  `docker/environments/`.
- **Docker networking & service discovery:** the Compose file declares **one shared
  named network** and attaches every container (gateway + 6 services + postgres + redis
  + kafka + rabbitmq) to it. Inside Docker, everything is addressed by its **Compose
  service name as the host — never `localhost`** (which would mean the container itself):
  `DATABASE_URL=…@postgres:5432/<db>`, `REDIS_URL=redis://redis:6379`,
  `KAFKA_BROKERS=kafka:9092` (internal listener), `RABBITMQ_URL=amqp://rabbitmq:5672`, and
  service-to-service URLs `http://identity-service:PORT`. The gateway's `service-registry`
  reads upstream URLs from env; no hardcoded host:port. `.env.example` documents both forms
  — service names for Docker, `localhost` only for running a single service bare on the host.
- **Graceful shutdown:** every service drains HTTP server → outbox sweeper → Kafka
  consumers → pg pool → Redis, with a 15s force-exit guard.
- Out of scope: gateway routing + central auth (FEAT-02); any domain-service
  business logic, endpoints, or events (those are later features); infra
  provisioning beyond the provided Compose stacks.

## Database tables (per service — the baseline each service owns)

Setup establishes, in **each** service's own database, the migration runner plus
the two cross-cutting tables that every service owns (no domain tables yet):

- `domain_events` — this service's transactional outbox (publisher writes here
  in-tx; the sweeper publishes to Kafka).
- `processed_events` — this service's consumer idempotency dedupe table.

`uuid_generate_v4()` PKs, `TIMESTAMPTZ` timestamps, `created_at`/`updated_at` on
every table. Domain tables (`users`, `payments`, `notifications`, …) are owned by
their service's later feature, and live **only** in that service's DB. No shared
DB, no cross-service foreign keys.

## Events emitted / consumed

- Establishes the event plumbing only, per service: `events/event.service.ts`
  (Kafka), `events/event.topics.ts` (aggregate topics — `user.events`,
  `payment.events`, … — with `resolveTopicForEvent` and catch-all `app.events`),
  and the per-service outbox sweeper. Payload schemas live in
  `packages/shared-contracts/events/`. No domain events are emitted by setup
  itself — services add their own in later features.

## Acceptance criteria

- [ ] `pnpm install` from the repo root succeeds; the only lockfile is the root
      `pnpm-lock.yaml` (no per-service lockfile).
- [ ] `pnpm-workspace.yaml` registers `gateway`, `services/*`, and `packages/*`;
      `pnpm -r exec tsc --noEmit` resolves `@app/shared-contracts` everywhere.
- [ ] `packages/shared-contracts` builds first and exports the envelope,
      `ErrorCode` + i18n keys, the PascalCase event Zod schemas, and the
      cross-service DTOs; no service hand-duplicates any of them.
- [ ] Each service validates its env at boot with Zod and fails fast
      (`process.exit(1)`) on any missing key; JWT/session secrets rejected if < 32 chars.
- [ ] `docker compose -f docker/compose/docker-compose.images.yml up` brings up
      Postgres + Redis + Kafka + RabbitMQ; Postgres init creates the six
      per-service databases.
- [ ] `pnpm -r db:migrate` applies each service's numbered migrations clean
      against its **own** fresh DB (idempotent on re-run; tracked in that DB's
      `migrations` table); every service has `domain_events` + `processed_events`.
- [ ] Each service connects only to its own DB; its Redis / Kafka / RabbitMQ
      clients connect on boot with no errors and a per-service Kafka `groupId`.
- [ ] `docker compose -f docker/compose/docker-compose.dev.yml up` boots the
      gateway + all 6 services; the gateway resolves upstreams by env/DNS (no
      hardcoded host:port).
- [ ] All containers share one named Docker network and reach infra + each other by
      **service name** (`postgres`/`redis`/`kafka`/`rabbitmq`/`<svc>-service`), never
      `localhost`; env files use service-name hosts for the Docker stack.
- [ ] `pnpm -r build` exits 0; each service boots; `GET /health` → 200 and
      `GET /health/ready` → 200 with all deps up (503 if any is down) for every
      service; the gateway exposes its `/health` stub.
- [ ] Graceful shutdown drains HTTP → outbox → Kafka → pg → Redis within the 15s
      guard in every service.
- [ ] Lint, typecheck, native build, and tests pass.

## Tasks

<!-- Left for /parse-features to decompose. Kit-only: the pipeline builds the
     monorepo, shared-contracts, each per-service skeleton, the gateway skeleton,
     and the dev Compose stack, then proves the whole fleet boots clean. -->
