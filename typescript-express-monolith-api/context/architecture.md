# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for agents — the gates reject violations. Derived from the
`typescript-express-monolith-api` reference template; keep it locked.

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

Build, `/review` and `/solve` run exactly these — keep them accurate.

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

Every file an agent creates must fit this tree; test files follow
**Test structure** below. New top-level folders require
developer approval first.

## Test structure (HARD)

Every project built from this template uses this exact test layout. Gate 4 fails any change whose test files break any rule below.

```
test/
├── main.spec.ts               ← lifecycle: bootstrap, startup, graceful shutdown
├── app.spec.ts                ← HTTP: root API, envelope, global errors
├── setup.ts                   ← self-contained test env (runner setup file)
├── helpers.ts                 ← fixtures, factories, mocks (no assertions)
├── configs/                   ← env.spec.ts, database.spec.ts, redis.spec.ts, kafka.spec.ts, …
├── database/                  ← migrate.spec.ts, seed.spec.ts
├── events/  queues/           ← mirror src/events, src/queues
├── modules/<name>-module/     ← mirrors the module: services/, repositories/, controllers/, validators/, …
├── shared/                    ← mirrors src/shared: middlewares/, providers/, utils/, outbox/, i18n/, …
└── e2e/                       ← app.e2e-spec.ts, <module>.e2e-spec.ts, migrate.e2e-spec.ts
```

Source → spec mapping:

```
src/server.ts                                      → test/main.spec.ts (lifecycle)
src/configs/env.ts                                 → test/configs/env.spec.ts
src/modules/auth-module/services/auth.service.ts   → test/modules/auth-module/services/auth.service.spec.ts
src/shared/outbox/outbox.sweeper.ts                → test/shared/outbox/outbox.sweeper.spec.ts
```

1. **One location only.** Every test file lives under `test/` at the project root — never next to a source file, never inside a module/feature folder, never in a second test folder.
2. **Fixed root files — nothing else at the root.** `main.spec.ts` covers lifecycle only: bootstrap, startup, graceful shutdown. (The entry file is `src/server.ts`; its spec is still named `main.spec.ts`.) `app.spec.ts` covers HTTP-level behavior only: root API, health, response envelope, global error handling, not-found. Drive the app via Supertest against `buildApp()`. `setup.ts` makes the suite self-contained: test env defaults (`NODE_ENV=test`, 32-char secrets, test DB/Redis URLs), global mocks for external providers, and global before/after hooks — no developer `.env` file is ever required to run tests. `helpers.ts` holds shared fixtures, factories, request builders and mocks — no assertions. Besides these four, the root holds only mirrored folders and `e2e/`.
3. **Mirror the source tree.** Every other spec sits at the path of the file it tests: same folder names, same file name, plus the `.spec.ts` suffix (`*.test.ts` is not used).
4. **One spec per source file.** Moving or renaming a source file moves or renames its spec in the same change.
5. **No catch-all spec.** Logic shared across the app is tested at the mirrored path of the file that owns it — never in a "global" / "misc" / "utils" spec.
6. **Specs import only source code and the helpers file** — never another spec, never a fixture defined inside another spec.
7. **End-to-end tests** live only in `test/e2e/` (Playwright), named `<area>.e2e-spec.ts`. Unit/integration specs never go there; the e2e folder may hold one `helpers` file of its own (route/bridge mocks, launch fixtures).
8. **Runner config follows the folder.** Unit runner: include `test/**/*.spec.ts`, exclude `test/e2e/**`, load `test/setup.ts` as its setup file. E2E runner: `test/e2e/**/*.e2e-spec.ts`. Coverage measures `src/`. Vitest: `include`/`setupFiles` in `vitest.config.ts`; Playwright `testDir: ./test/e2e`. If the config disagrees with this section, fix the config in the same change.
9. **Same tree in every template.** The root file names (`main`, `app`, `setup`, `helpers`, `e2e/`) are identical across all stacks, so a developer moving between a TS and a Python API finds the same layout. A change to this rule is applied to every template at once.
10. **Legacy layout is drift, not precedent.** If existing code or a feature spec places tests elsewhere (e.g. a module's own `tests/` folder or `*.test.ts` files), new and modified tests still follow this section; moving the old ones is its own change — surface the drift to the developer, never silently mass-move files.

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
