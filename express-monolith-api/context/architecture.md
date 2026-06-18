# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for Builders — QA rejects violations. Derived from the
`express-monolith-api` reference template; keep it locked.

## Stack

| Layer                 | Technology                                              | Role               |
| --------------------- | ------------------------------------------------------- | ------------------ |
| Runtime               | Node.js ≥ 20 (`node:20-alpine`)                         | server runtime     |
| Language              | TypeScript 5.3 — strict, ES2022, `module: Node16`       | all source         |
| Web framework         | Express 5                                               | HTTP API           |
| Database              | PostgreSQL 16 via `pg` Pool (raw parameterized SQL)     | persistence        |
| Migrations            | numbered forward-only `.sql` files, tracked in a `migrations` table | schema               |
| Cache / sessions      | Redis 7 via `ioredis`                                   | cache, rate-limit store, ephemeral state |
| Events                | Kafka 3.9 via `kafkajs` + transactional outbox          | async domain events |
| Job queue             | RabbitMQ 4.1 via `amqplib`; BullMQ/`bull` on Redis      | background work    |
| Realtime              | Socket.IO (JWT-authed handshake)                        | push to clients    |
| Validation            | Zod                                                     | input + env validation |
| Auth                  | JWT access+refresh, `bcryptjs`, `otplib` (2FA)          | identity |
| Logging               | `pino` (+ `pino-pretty` in dev)                         | structured logs |
| API docs              | `swagger-jsdoc` + `swagger-ui-express`                  | `/api/docs` |
| Integrations          | Stripe, Cloudinary, Nodemailer (SMTP), Twilio (SMS), Telegram, PDFKit, sharp | providers |
| Testing               | Vitest (unit/integration), Playwright (e2e), Supertest  | tests |
| Quality               | ESLint + Prettier, Husky + lint-staged                  | lint/format/hooks |
| Build                 | `tsc` + `tsc-alias` (resolves path aliases)             | compile to `dist/` |

Package manager: **pnpm** is canonical — a committed `pnpm-lock.yaml` is the only
lockfile, CI runs `pnpm`, and the Playwright webServer runs `pnpm build`. Use pnpm
for all install/run/build commands; do not introduce a second lockfile.

## Commands

| Action | Command |
| --- | --- |
| Dev server | `pnpm dev` (tsx watch `src/server.ts`) |
| Lint | `pnpm lint` |
| Format check | `pnpm format:check` |
| Typecheck | `pnpm exec tsc --noEmit` |
| Build (native gate) | `pnpm build` (`tsc` + `tsc-alias`) |
| Tests | `pnpm test` (vitest run) |
| E2E | `pnpm e2e` (Playwright) |
| Migrate | `pnpm db:migrate` |
| Seed | `pnpm db:seed` |
| Start (prod) | `pnpm start` (`node dist/server.js`) |
| Full dev stack (app + infra) | `docker compose -f docker/compose/docker-compose.dev.yml up` |
| Infra only (no app) | `docker compose -f docker/compose/docker-compose.images.yml up` |

QA and Builders run exactly these — keep them accurate.

## Folder structure

TypeScript path aliases (tsconfig): `@/*`, `@configs/*`, `@modules/*`,
`@shared/*`, `@events/*`, `@database/*`.

```
src/
├── server.ts                  ← bootstrap: buildApp() + start() + graceful shutdown
├── configs/                   ← env (Zod), database (pg Pool), redis, kafka, rabbitmq, swagger
├── database/
│   ├── database.ts            ← runMigrations() (idempotent, tracked)
│   ├── migrate.ts / seed.ts   ← runners
│   ├── migrations/*.sql       ← numbered, forward-only
│   └── seeds/
├── events/                    ← event.service, event.topics, publishers/, subscribers/
├── queues/                    ← queue.service, queue.names
├── modules/<name>-module/     ← one folder per domain module (see Module shape)
├── routes/index.ts            ← mounts every module router under /api/v1
└── shared/
    ├── middlewares/           ← auth, permission, error, not-found, rate-limit, request-id, request-logger, security
    ├── providers/             ← email, sms, storage, stripe, telegram, realtime, cache, cron
    ├── utils/                 ← logger, readiness, response, transaction, validator, bcrypt, crypto, asynchandler, idempotency
    ├── constants/             ← errors, roles, status
    ├── errors/                ← app.error
    ├── i18n/                  ← translator, locales, messages
    ├── outbox/                ← outbox.repository, outbox.sweeper
    ├── cache/                 ← cache.service
    ├── types/                 ← api.types, express.d.ts, i18n.types, provider.types
    └── validators/            ← pagination

Dockerfile                     ← multi-stage: development / builder / production
docker/
├── compose/                   ← docker-compose.{dev,images,staging,production}.yml
├── environments/              ← postgres.env, redis.env, kafka.env, rabbitmq.env
└── images/                    ← postgres/, redis/, kafka/, rabbitmq/, nginx/ (Dockerfile + conf each)
```

### Module shape (every `modules/<name>-module/`)

```
<name>.module.ts   ← Router aggregator; sub-routers self-prefix (e.g. /auth, /profile)
routes/            ← express routers
controllers/       ← thin: parse → validate → call service → send response
services/          ← business logic (functional exports)
repositories/      ← raw parameterized SQL only
models/            ← TS interfaces for DB row shapes
validators/        ← Zod schemas
subscribers/       ← Kafka event consumers (optional)
queue/             ← queue workers (optional)
jobs/ webhooks/ utils/   ← optional, as needed
tests/
```

Every file a Builder creates must fit this tree. New top-level folders require
developer approval first.

## Boundary rules (HARD)

1. Controllers stay thin — parse, validate, delegate, respond. No business logic.
2. Business logic lives in services; **all SQL lives in repositories** (raw
   parameterized `pool.query`, never string-built).
3. No raw DB rows returned to the client — map to response types via the envelope.
4. Modules do not import each other's repositories/services directly — cross-module
   communication goes through Kafka events or shared providers.
5. Module routers self-prefix and are aggregated in `routes/index.ts`, mounted at `/api/v1`.
6. Never mutate data structures — return new objects (immutability everywhere).
7. Multi-write operations run inside a transaction (`shared/utils/transaction.ts`).

## Cross-cutting invariants

- **Env validated at boot** with Zod (`configs/env.ts`); invalid env → `process.exit(1)`.
- **Secrets ≥ 32 chars** (JWT access/refresh, session token) — enforced by the schema.
- **Migrations** numbered, forward-only, idempotent; `uuid_generate_v4()` PKs;
  `TIMESTAMPTZ` timestamps; soft deletes via `deleted_at`.
- **Graceful shutdown** drains HTTP server → outbox sweeper → pg pool → redis, with a
  15s force-exit guard.
- **Health endpoints**: `/health` + `/health/live` (liveness), `/health/ready`
  (readiness probes Postgres/Redis/Kafka/RabbitMQ, returns 503 if any is down).
- **Response envelope** (`shared/types/api.types.ts`):
  - success: `{ success: true, data, meta? }`
  - error: `{ success: false, error: { code, message, fields? } }`
  - paginated: `data` is the items array, `meta: { page, limit, total, totalPages }`
- All user-facing strings go through i18n (`shared/i18n`).
- **Docker networking** — two dev modes: (a) **full stack in Docker** —
  `docker/compose/docker-compose.dev.yml` runs the app + Postgres + Redis + Kafka +
  RabbitMQ; (b) **infra-only** — `docker/compose/docker-compose.images.yml` runs just
  the infra while the app runs on the host via `pnpm dev`. All containers join **one
  shared named Docker network** (declared in the Compose file, attached to every
  container). When the app runs **inside** Docker it reaches infra by **Compose
  service name as the host — never `localhost`** (which inside a container means the
  container itself): `DATABASE_URL=postgresql://…@postgres:5432/<db>`,
  `REDIS_URL=redis://redis:6379`, `KAFKA_BROKERS=kafka:9092` (internal listener),
  `RABBITMQ_URL=amqp://rabbitmq:5672`. When the app runs **on the host** against
  infra-only Docker, use `localhost` + the published ports. `.env.example` documents
  **both** forms.

## Decisions log

Locked decisions agents must not re-litigate.

- **Raw SQL over ORM** — repositories use `pg` with parameterized queries; no ORM.
- **Transactional outbox for events** — publishers write domain events in the
  caller's transaction; a sweeper publishes them to Kafka, so events commit
  atomically with state changes.
- **Modular monolith** — one deployable, domain modules isolated by folder + event
  boundaries (not separate services).
- **Service-name hosts inside Docker** — all containers share one named network;
  in-Docker the app addresses infra by Compose service name (never `localhost`),
  host-run uses `localhost` + published ports. `.env.example` documents both.
