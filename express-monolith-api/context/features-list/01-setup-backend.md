# Feature 01 — Backend Setup & Scaffold

- Feature ID: FEAT-01
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: none (this is the foundation — every other feature depends on it)

> Source of truth for the project scaffold. `/parse-features 01` turns the
> `## Tasks` note below into `context/tasks-list/01-setup-backend-tasks.md`.
> No feature module may start until this feature builds and boots green.
>
> Template note: this Express + TypeScript modular-monolith foundation already
> exists in this template (`src/server.ts`, `src/configs/*`, `src/database/*`,
> brokers wired, health endpoints live). This spec documents that foundation so
> a derived project can stand it up and prove it boots clean.

## Goal

Stand up the API as a runnable Express modular monolith: validated env, a
PostgreSQL connection with forward-only SQL migrations, Redis / Kafka / RabbitMQ
wired, health/liveness/readiness endpoints, the response envelope and shared
middleware in place, and a clean `pnpm build` + boot. This is the first thing
proven runnable — not a domain module.

## Stack (locked — from `context/architecture.md`)

| Layer            | Technology                                                              | Role                    |
| ---------------- | ---------------------------------------------------------------------- | ----------------------- |
| Runtime          | Node.js ≥ 20 (`node:20-alpine`)                                        | server runtime          |
| Language         | TypeScript 5.3 — strict, ES2022, `module: Node16`                      | all source              |
| Web framework    | Express 5                                                              | HTTP API                |
| Database         | PostgreSQL 16 via `pg` Pool (raw parameterized SQL)                    | persistence             |
| Migrations       | numbered forward-only `.sql` files, tracked in a `migrations` table    | schema                  |
| Cache / sessions | Redis 7 via `ioredis`                                                  | cache, rate-limit, state|
| Events           | Kafka 3.9 via `kafkajs` + transactional outbox                        | async domain events     |
| Job queue        | RabbitMQ 4.1 via `amqplib`; BullMQ / `bull` on Redis                  | background work         |
| Realtime         | Socket.IO (JWT-authed handshake)                                       | push to clients         |
| Validation       | Zod                                                                    | input + env validation  |
| Auth             | JWT access+refresh, `bcryptjs`, `otplib` (2FA)                        | identity primitives     |
| Logging          | `pino` (+ `pino-pretty` in dev)                                        | structured logs         |
| API docs         | `swagger-jsdoc` + `swagger-ui-express`                                 | `/api/docs`             |
| Integrations     | Stripe, Cloudinary, Nodemailer (SMTP), Twilio (SMS), Telegram, PDFKit, sharp | providers        |
| Testing          | Vitest (unit/integration), Playwright (e2e), Supertest                | tests                   |
| Quality          | ESLint + Prettier, Husky + lint-staged                                | lint/format/hooks       |
| Build            | `tsc` + `tsc-alias` (resolves `@`-aliases)                            | compile to `dist/`      |

Package manager: **pnpm** is canonical (committed `pnpm-lock.yaml`; CI and the
Playwright webServer both run `pnpm`). Path aliases (tsconfig):
`@/*`, `@configs/*`, `@modules/*`, `@shared/*`, `@events/*`, `@database/*`.

## Folder structure (HARD CONTRACT — see `context/architecture.md`)

```
src/
├── server.ts                  ← bootstrap: buildApp() + start() + graceful shutdown
├── configs/                   ← env (Zod), database (pg Pool), redis, kafka, rabbitmq, swagger
├── database/                  ← database.ts (runMigrations), migrate.ts, seed.ts, migrations/*.sql, seeds/
├── events/                    ← event.service, event.topics, publishers/, subscribers/
├── queues/                    ← queue.service, queue.names
├── modules/<name>-module/     ← one folder per domain module
├── routes/index.ts            ← mounts every module router under /api/v1
└── shared/                    ← middlewares, providers, utils, constants, errors, i18n, outbox, cache, types, validators

Dockerfile                     ← multi-stage: development / builder / production
docker/{compose,environments,images}
scripts/{deploy,health}.sh     ← deploy.sh + health.sh only (no rollback/smoke)
```

## Scope

- **Env (Zod, fail-fast):** `configs/env.ts` validates every required var at boot;
  invalid/missing → `process.exit(1)`. Secrets (JWT access, JWT refresh, session
  token) enforced **≥ 32 chars** by the schema. Loads `.env.local` then `.env`
  (real process env wins).
- **Database + migrations:** `pg` Pool honoring `DB_POOL_MIN`/`DB_POOL_MAX`;
  `database.ts#runMigrations()` is idempotent — creates the `uuid-ossp` extension
  and a `migrations` table, then applies numbered forward-only `.sql` files. PKs
  via `uuid_generate_v4()`, `TIMESTAMPTZ` timestamps, soft delete via `deleted_at`.
- **Brokers wired:** Redis (`ioredis`), Kafka (`kafkajs`) + transactional outbox
  sweeper, RabbitMQ (`amqplib`) queue service — all connect on boot, none crash
  the process when reconnecting.
- **Docker networking (two dev modes):** **full stack in Docker**
  (`docker/compose/docker-compose.dev.yml` — app + Postgres + Redis + Kafka +
  RabbitMQ) and **infra-only** (`docker/compose/docker-compose.images.yml` — infra
  only, app runs on the host via `pnpm dev`). All containers join **one shared named
  Docker network**; the app addresses infra by **Compose service name as the host
  when running inside Docker — never `localhost`** (`postgres:5432`, `redis:6379`,
  `kafka:9092` internal listener, `rabbitmq:5672`), and by `localhost` + published
  ports when running on the host. `.env.example` documents both forms; the Compose
  file declares the shared network and attaches every container to it.
- **Delivery providers wired:** `shared/providers` cover email (Nodemailer SMTP),
  SMS (Twilio), and **Telegram** (`telegram.provider.ts`, env
  `TELEGRAM_BOT_TOKEN` / `TELEGRAM_BOT_USERNAME` / `TELEGRAM_WEBHOOK_SECRET`),
  plus Stripe, Cloudinary, realtime (Socket.IO), PDFKit. The message module fans
  delivery out to per-channel RabbitMQ queues (`email.jobs` / `sms.jobs` /
  `telegram.jobs`).
- **Health endpoints:** `GET /health` + `GET /health/live` (liveness) and
  `GET /health/ready` (readiness probes Postgres / Redis / Kafka / RabbitMQ;
  returns 503 if any dependency is down).
- **Request layer foundation:** shared middlewares (auth, permission, error,
  not-found, rate-limit, request-id, request-logger, security) and the response
  envelope (`shared/utils/response.ts` → `sendSuccess`/`sendCreated`/
  `sendNoContent`/`sendPaginated`/`sendError`).
- **Graceful shutdown:** drains HTTP server → outbox sweeper → pg pool → Redis,
  with a 15s force-exit guard.
- **API docs + routing:** Swagger UI at `/api/docs`; `routes/index.ts` aggregates
  every module router under `/api/v1`.
- Out of scope: any domain-module business logic (those are FEAT-02..07);
  infra provisioning beyond the provided Docker Compose stacks.

## Database tables

This feature owns the migration runner and the schema scaffolding (`migrations`
table, `uuid-ossp` extension) plus the cross-cutting tables that are not owned by
a single domain module:

- `domain_events` — transactional outbox rows (publisher writes here in-tx).
- `processed_events` — consumer idempotency dedupe table.

Domain tables (`users`, `payments`, `notifications`, …) are owned by their
modules (FEAT-02..07). The full numbered migration set ships with the template.

## Events emitted / consumed

- Establishes the event plumbing only: `events/event.service.ts` (Kafka),
  `events/event.topics.ts` (`user.events`, `payment.events`, catch-all
  `app.events` via `resolveTopicForEvent`), and the outbox sweeper
  (`shared/outbox/outbox.sweeper.ts`). No domain events are emitted by setup
  itself — modules add their own.

## Acceptance criteria

- [ ] `pnpm install` succeeds; the single committed lockfile is `pnpm-lock.yaml`.
- [ ] `.env.local` created from `.env.example` with real secrets (gitignored,
      never committed); `.env.example` mirrors every key with placeholders.
- [ ] `configs/env.ts` validates all required vars at boot with Zod and fails fast
      (`process.exit(1)`) on any missing key; JWT/session secrets rejected if < 32 chars.
- [ ] `docker compose -f docker/compose/docker-compose.images.yml up` brings up
      Postgres + Redis + Kafka + RabbitMQ locally.
- [ ] All containers share one named Docker network; in-Docker the app reaches infra
      by Compose service name (never `localhost`), host-run uses `localhost` +
      published ports — `.env.example` documents both forms.
- [ ] `pnpm db:migrate` applies all numbered migrations clean against a fresh DB
      (idempotent on re-run; tracked in the `migrations` table).
- [ ] DB pool + Redis + Kafka + RabbitMQ clients connect on boot with no errors.
- [ ] `pnpm build` exits 0; `pnpm start` boots; `GET /health` → 200;
      `GET /health/ready` → 200 with all dependencies up (503 if any is down).
- [ ] Swagger UI renders at `/api/docs`; `routes/index.ts` mounts module routers at `/api/v1`.
- [ ] Graceful shutdown drains HTTP → outbox → pg → Redis within the 15s guard.
- [ ] Lint, typecheck, native build, and tests pass.

## Tasks

<!-- Left for /parse-features to decompose. The foundation already exists in the
     template; tasks here are the stand-up/verify steps: env reconcile, brokers up,
     migrate, boot smoke. -->
