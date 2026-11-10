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

test/                          ← mirrors src/ (see Test structure)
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
```

Every file a Builder creates must fit this tree; test files follow
**Test structure** below. New top-level folders require
developer approval first.

## Test structure (HARD)

Applies to every project built from this template. QA rejects a task whose test files break any rule below.

```
src/server.ts                                      → test/server.spec.ts
src/configs/env.ts                                 → test/configs/env.spec.ts
src/modules/auth-module/services/auth.service.ts   → test/modules/auth-module/services/auth.service.spec.ts
src/shared/outbox/outbox.sweeper.ts                → test/shared/outbox/outbox.sweeper.spec.ts
```

```
test/
├── server.spec.ts             ← lifecycle only: bootstrap, startup, graceful shutdown
├── app.spec.ts                ← HTTP only: root API, response envelope, global errors
├── helpers.ts                 ← shared fixtures, factories, mocks (no assertions)
├── configs/                   ← env.spec.ts, database.spec.ts, redis.spec.ts, kafka.spec.ts, …
├── database/                  ← migrate.spec.ts, seed.spec.ts
├── events/  queues/           ← mirror src/events, src/queues
├── modules/<name>-module/     ← mirrors the module: services/, repositories/, controllers/, validators/, …
├── shared/                    ← mirrors src/shared: middlewares/, providers/, utils/, outbox/, i18n/, …
└── e2e/                       ← app.e2e-spec.ts, <module>.e2e-spec.ts, migrate.e2e-spec.ts
```

1. **One location only.** Every test file lives under `test/` — never next to a source file, never inside a module/feature folder, never in a second test folder.
2. **Mirror the source tree.** `test/` mirrors `src/` one-to-one. Same folder names, same file names, plus the `.spec.ts` suffix (`*.test.ts` is not used).
3. **One spec per source file**, at its mirrored path. Moving or renaming a source file moves or renames its spec in the same task.
4. **No catch-all spec.** Logic shared across the app is tested at the mirrored path of the file that owns it — never in a "global" / "misc" / "utils" spec file.
5. **Shared test code** lives in `test/helpers.ts` (fixtures, factories, mocks, env defaults; split into `test/helpers/` when it grows). Specs never import from other specs.
6. **End-to-end tests** live only in `test/e2e/`, named `<area>.e2e-spec.ts`. Unit/integration specs never go there, and e2e specs never go anywhere else.
7. **Two named root specs, nothing else at the root.** `server.spec.ts` covers lifecycle only (bootstrap, startup, graceful shutdown). `app.spec.ts` covers HTTP-level behavior only (root API, response envelope, global error handling). Everything else sits at its mirrored path.
8. **Runner config follows the folder.** The unit runner includes only `test/**/*.spec.ts` (excluding `test/e2e/`); the e2e runner points at `test/e2e/`; coverage measures `src/`. If the config disagrees, fix it in the same task.
9. **Legacy layout is drift, not precedent.** If existing code or a feature spec places tests elsewhere (e.g. a module's own `tests/` folder), new and modified tests still go to the mirrored path; moving the old ones is its own task — surface the drift to the developer, never silently mass-move files.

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
