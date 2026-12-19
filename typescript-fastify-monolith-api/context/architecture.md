# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for agents — the gates reject violations. Derived from the
`typescript-fastify-monolith-api` reference template; keep it locked.

## Stack

| Layer                 | Technology                                              | Role               |
| --------------------- | ------------------------------------------------------- | ------------------ |
| Runtime               | Node.js ≥ 20 (`node:20-alpine`)                         | server runtime     |
| Language              | TypeScript 5.3 — strict, ES2022, `module: Node16`       | all source         |
| Web framework         | Fastify 5 (plugins + hooks + route plugins)             | HTTP API           |
| Database              | PostgreSQL 16 via `pg` Pool (raw parameterized SQL)     | persistence        |
| Migrations            | numbered forward-only `.sql` files, tracked in a `migrations` table | schema               |
| Cache / sessions      | Redis 7 via `ioredis`                                   | cache, rate-limit store, ephemeral state |
| Events                | Kafka 3.9 via `kafkajs` (+ a transactional outbox for a subset of events) | async domain events |
| Job queue             | RabbitMQ 4.1 via `amqplib`; BullMQ (`bullmq`) on Redis is a dependency but the only async worker in use is the RabbitMQ email/SMS worker | background work    |
| Realtime              | `@fastify/websocket` (JWT-authed `/ws` upgrade)         | push to clients    |
| Validation            | Zod                                                     | input + env validation |
| Auth                  | JWT access+refresh (`jsonwebtoken`), `bcryptjs`, `otplib` (2FA) | identity |
| Logging               | `pino` (+ `pino-pretty` in dev)                         | structured logs |
| API docs              | `@fastify/swagger` + `@fastify/swagger-ui`              | `/api/docs` |
| HTTP plumbing         | `@fastify/cors`, `@fastify/helmet`, `@fastify/rate-limit`, `@fastify/cookie`, `@fastify/compress`, `@fastify/multipart` | request layer |
| Integrations          | Stripe, Cloudinary, Nodemailer (SMTP), Twilio (SMS), Telegram, PDFKit, sharp | providers |
| Scheduler             | `croner` (in-process cron via `cronProvider`)           | scheduled jobs |
| Testing               | Vitest (unit/integration via `app.inject()`), Playwright (e2e) | tests |
| Quality               | ESLint + Prettier, Husky + lint-staged                  | lint/format/hooks |
| Build                 | `tsc` + `tsc-alias` (resolves path aliases)             | compile to `dist/` |

Package manager: **pnpm** is canonical (`pnpm-lock.yaml` is the committed lockfile;
CI runs `pnpm install --frozen-lockfile`). Do not mix package managers.

## Commands

| Action | Command |
| --- | --- |
| Dev server | `pnpm run dev` (tsx watch `src/server.ts`) |
| Lint | `pnpm run lint` (`eslint src --ext .ts`) |
| Format check | `pnpm run format:check` |
| Typecheck / Build (native gate) | `pnpm run build` (`tsc` + `tsc-alias`) |
| Tests | `pnpm test` (vitest run) |
| Test coverage | `pnpm run test:coverage` |
| E2E | `pnpm run e2e` (Playwright) |
| Migrate | `pnpm run db:migrate` |
| Seed | `pnpm run db:seed` |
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
└── shared/
    ├── hooks/                 ← auth, permission, request-logger (Fastify lifecycle hooks)
    ├── plugins/              ← security, rate-limit, user, ws (fastify-plugin wrappers)
    ├── providers/            ← email, sms, storage, stripe, telegram, realtime, cache, cron
    ├── utils/                ← logger, readiness, response, transaction, validator, bcrypt, crypto, idempotency, invoice-pdf
    ├── constants/            ← errors, roles, status
    ├── errors/               ← app.error
    ├── i18n/                 ← translator, locales, messages
    ├── outbox/               ← outbox.repository, outbox.sweeper
    ├── cache/                ← cache.service
    ├── types/                ← api.types, fastify.d.ts, i18n.types, provider.types
    └── validators/           ← pagination

test/                          ← mirrors src/ (see Test structure)
Dockerfile                     ← multi-stage: development / builder / production
docker/
├── compose/                   ← docker-compose.{dev,images,staging,production}.yml
├── environments/              ← postgres.env, redis.env, kafka.env, rabbitmq.env
└── images/                    ← postgres/, redis/, kafka/, rabbitmq/, nginx/ (Dockerfile + conf each)
scripts/                       ← deploy.sh, health.sh
.github/workflows/             ← ci-checking.yml, cd-staging.yml, cd-production.yml
```

### Module shape (every `modules/<name>-module/`)

```
<name>.module.ts   ← plugin aggregator; registers sub-route plugins with self-prefixes (e.g. /auth, /profile)
routes/            ← Fastify route plugins (async (app) => { app.<verb>(path, { schema }, handler) })
controllers/       ← thin: parse → validate → call service → send response (optional; small modules inline in routes)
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
├── app.spec.ts                ← HTTP via app.inject(): root API, envelope, errors
├── setup.ts                   ← self-contained test env (runner setup file)
├── helpers.ts                 ← fixtures, factories, mocks (no assertions)
├── configs/                   ← env.spec.ts, database.spec.ts, redis.spec.ts, kafka.spec.ts, …
├── database/                  ← migrate.spec.ts, seed.spec.ts
├── events/  queues/           ← mirror src/events, src/queues
├── modules/<name>-module/     ← mirrors the module: routes/, services/, repositories/, validators/, …
├── shared/                    ← mirrors src/shared: hooks/, plugins/, providers/, utils/, outbox/, …
└── e2e/                       ← app.e2e-spec.ts, <module>.e2e-spec.ts, migrate.e2e-spec.ts
```

Source → spec mapping:

```
src/server.ts                                      → test/main.spec.ts (lifecycle)
src/configs/env.ts                                 → test/configs/env.spec.ts
src/modules/auth-module/services/auth.service.ts   → test/modules/auth-module/services/auth.service.spec.ts
src/shared/hooks/auth.ts                           → test/shared/hooks/auth.spec.ts
```

1. **One location only.** Every test file lives under `test/` at the project root — never next to a source file, never inside a module/feature folder, never in a second test folder.
2. **Fixed root files — nothing else at the root.** `main.spec.ts` covers lifecycle only: bootstrap, startup, graceful shutdown. (The entry file is `src/server.ts`; its spec is still named `main.spec.ts`.) `app.spec.ts` covers HTTP-level behavior only: root API, health, response envelope, global error handling, not-found. Drive the app via `app.inject()` (no Supertest). `setup.ts` makes the suite self-contained: test env defaults (`NODE_ENV=test`, 32-char secrets, test DB/Redis URLs), global mocks for external providers, and global before/after hooks — no developer `.env` file is ever required to run tests. `helpers.ts` holds shared fixtures, factories, request builders and mocks — no assertions. Besides these four, the root holds only mirrored folders and `e2e/`.
3. **Mirror the source tree.** Every other spec sits at the path of the file it tests: same folder names, same file name, plus the `.spec.ts` suffix (`*.test.ts` is not used).
4. **One spec per source file.** Moving or renaming a source file moves or renames its spec in the same change.
5. **No catch-all spec.** Logic shared across the app is tested at the mirrored path of the file that owns it — never in a "global" / "misc" / "utils" spec.
6. **Specs import only source code and the helpers file** — never another spec, never a fixture defined inside another spec.
7. **End-to-end tests** live only in `test/e2e/` (Playwright), named `<area>.e2e-spec.ts`. Unit/integration specs never go there; the e2e folder may hold one `helpers` file of its own (route/bridge mocks, launch fixtures).
8. **Runner config follows the folder.** Unit runner: include `test/**/*.spec.ts`, exclude `test/e2e/**`, load `test/setup.ts` as its setup file. E2E runner: `test/e2e/**/*.e2e-spec.ts`. Coverage measures `src/`. Vitest: `include`/`setupFiles` in `vitest.config.ts`; Playwright `testDir: ./test/e2e`. If the config disagrees with this section, fix the config in the same change.
9. **Same tree in every template.** The root file names (`main`, `app`, `setup`, `helpers`, `e2e/`) are identical across all stacks, so a developer moving between a TS and a Python API finds the same layout. A change to this rule is applied to every template at once.
10. **Legacy layout is drift, not precedent.** If existing code or a feature spec places tests elsewhere (e.g. a module's own `tests/` folder or `*.test.ts` files), new and modified tests still follow this section; moving the old ones is its own change — surface the drift to the developer, never silently mass-move files.

## Boundary rules (HARD)

1. Route handlers stay thin — parse, validate, delegate, respond. No business logic.
2. Business logic lives in services; **all SQL lives in repositories** (raw
   parameterized `pool.query`, never string-built).
3. No raw DB rows returned to the client — map to response types via the envelope.
4. Modules do not import each other's repositories/services directly — cross-module
   communication goes through Kafka events or shared providers.
5. Module plugins self-prefix their sub-routes and are registered in `server.ts`
   under `{ prefix: '/api/v1' }`.
6. Never mutate data structures — return new objects (immutability everywhere).
7. Multi-write operations run inside a transaction (`shared/utils/transaction.ts`).

## Cross-cutting invariants

- **Env validated at boot** with Zod (`configs/env.ts`); invalid env → `process.exit(1)`.
- **Secrets ≥ 32 chars** (JWT access/refresh, session token) — enforced by the schema.
- **Migrations** numbered, forward-only, idempotent; `uuid_generate_v4()` PKs;
  `TIMESTAMPTZ` timestamps; soft deletes via `deleted_at`.
- **Graceful shutdown** drains `app.close()` → outbox sweeper → pg pool → redis, with a
  15s force-exit guard.
- **Health endpoints**: `/health` + `/health/live` (liveness), `/health/ready`
  (readiness probes Postgres/Redis/Kafka/RabbitMQ, returns 503 if any is down).
- **Docker networking**: two dev modes — full stack
  (`docker/compose/docker-compose.dev.yml` runs app + Postgres + Redis + Kafka +
  RabbitMQ) and infra-only (`docker/compose/docker-compose.images.yml` runs just
  infra while the app runs on the host via `pnpm dev`). All containers join one
  shared named Docker network. App **inside** Docker reaches infra by **Compose
  service name as host — never `localhost`** (`postgres:5432`, `redis:6379`,
  `kafka:9092` internal listener, `rabbitmq:5672`); app **on the host** against
  infra-only uses `localhost` + published ports. `.env.example` documents both forms.
- **Response envelope** (`shared/types/api.types.ts`):
  - success: `{ success: true, data, meta? }`
  - error: `{ success: false, error: { code, message, fields? } }`
  - paginated: `data` is the items array, `meta: { page, limit, total, totalPages }`
- All user-facing strings go through i18n (`shared/i18n`).

## Decisions log

Locked decisions agents must not re-litigate.

- **Raw SQL over ORM** — repositories use `pg` with parameterized queries; no ORM.
- **Outbox is partial, not universal** — the `domain_events` table + `shared/outbox/*`
  (repository + sweeper) exist and the sweeper IS started in `server.ts`, but only a
  subset of events flow through it. `UserSignedUp` (publisher takes a `PoolClient` and
  calls `insertEvent` in the caller's tx) and both payment events (`PaymentConfirmed`,
  `PaymentRefunded`) use the transactional outbox. Every other user event
  (`UserLoggedIn`, `UserLoggedOut`, `LoginRateLimited`, `PasswordChanged`, the role
  events, the staff/closure events, `AccountDeleted`) publishes directly to Kafka via
  `eventService.publish(...)` — NOT through the outbox, so those have no
  commit-atomicity guarantee. Do not document a blanket transactional-outbox guarantee.
- **Modular monolith** — one deployable, domain modules isolated by folder + event
  boundaries (not separate services).
- **Native request layer is Fastify-idiomatic** — cross-cutting concerns are
  `fastify-plugin` plugins (`shared/plugins/*`) and lifecycle hooks
  (`shared/hooks/*`); the agnostic core (models, repositories, services, validators,
  queue, subscribers) stays byte-identical to the Express template.
- **Global error & not-found handlers** are set on the root instance in `buildApp`
  before module plugins register, so encapsulated child scopes inherit them.
- **Docker networking — service-name hosts** — containers share one named network;
  the dockerized app addresses infra by Compose service name (`postgres`, `redis`,
  `kafka`, `rabbitmq`), never `localhost`. Host-run app uses `localhost` + published ports.
