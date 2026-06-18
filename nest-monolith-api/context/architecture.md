# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for Builders — QA rejects violations. Derived from the
`nest-monolith-api` reference template; keep it locked.

## Stack

| Layer                 | Technology                                              | Role               |
| --------------------- | ------------------------------------------------------- | ------------------ |
| Runtime               | Node.js ≥ 20 (`node:20-alpine`)                         | server runtime     |
| Language              | TypeScript 5.7 — strict, ES2022, `module: commonjs`, decorators + metadata on | all source |
| Framework             | NestJS 10 on the **Fastify** adapter (`@nestjs/platform-fastify`) | HTTP API |
| Database              | PostgreSQL 16 via **TypeORM `DataSource`** used as a query runner (`dataSource.query`) — raw parameterized SQL only, no entity ORM mapping | persistence |
| Migrations            | numbered forward-only `.sql` files, tracked in a `migrations` table | schema |
| Cache / sessions      | Redis 7 via `ioredis`                                   | cache, rate-limit store, ephemeral state |
| Events                | Kafka 3.9 via `kafkajs` — events publish directly via `producer.send()` (`events/event.service.ts`); an outbox is scaffolded (`shared/outbox/*`, migration 023) but NOT wired | async domain events |
| Job queue             | RabbitMQ 4.1 via `amqplib`                              | background work    |
| Scheduling            | `@nestjs/schedule` `ScheduleModule.forRoot()` imported in `app.module.ts`; the analytics rollup uses a custom `shared/providers/cron.provider` (croner) and is NOT wired at boot | scheduled jobs     |
| Realtime              | WebSocket push via the `ws` library (`shared/providers/realtime.provider.ts`, per-user socket registry) — NOT socket.io | push to clients |
| Validation            | Zod (via a `ZodValidationPipe`); env validated with Zod | input + env validation |
| Auth                  | JWT access+refresh (`jsonwebtoken`), password hashing via `bcryptjs` (`shared/utils/bcrypt.ts`, SALT_ROUNDS=12), `otplib` (2FA) | identity |
| Logging               | `pino` via `nestjs-pino` (`pino-pretty` in dev)         | structured logs |
| API docs              | `@nestjs/swagger`                                       | `/api/docs` |
| Integrations          | Stripe, Cloudinary, Nodemailer (SMTP), Telegram, PDFKit, QRCode | providers |
| Testing               | Jest + ts-jest (`@nestjs/testing`)                      | tests |
| Quality               | ESLint + Prettier, Husky + lint-staged                  | lint/format/hooks |
| Build                 | `tsc -p tsconfig.json` (path aliases via tsconfig `paths`) | compile to `dist/` |

Package manager: **pnpm** is canonical for this project (real infra, `pnpm test`).
Use one lockfile; do not mix package managers.

## Commands

| Action | Command |
| --- | --- |
| Dev server | `pnpm run start:dev` (`ts-node -r tsconfig-paths/register src/main.ts`) |
| Lint | `pnpm run lint` |
| Format check | `pnpm run format:check` |
| Typecheck | `pnpm run typecheck` (`tsc --noEmit`) |
| Build (native gate) | `pnpm run build` (`tsc -p tsconfig.json`) |
| Start (prod) | `pnpm start` → `node dist/src/main.js` |
| Tests | `pnpm test` (jest) |
| Migrate | `pnpm run db:migrate` |
| Seed | `pnpm run db:seed` |
| Full dev stack (app + infra) | `docker compose -f docker/compose/docker-compose.dev.yml up` |
| Infra only (no app) | `docker compose -f docker/compose/docker-compose.images.yml up` |

CRITICAL — run the built output, never `tsx`/`ts-node` in prod: NestJS DI relies on
emitted decorator metadata. Build with `tsc -p tsconfig.json`, then run
`node dist/src/main.js`. (`tsx` does not emit decorator metadata and DI breaks.)

QA and Builders run exactly these — keep them accurate.

## Folder structure

TypeScript path aliases (tsconfig `paths`, resolved at build by `tsc` and at dev by
`tsconfig-paths`): `@/*`, `@configs/*`, `@modules/*`, `@shared/*`, `@events/*`,
`@queues/*`, `@database/*`. Use them — do not write deep `../../..` chains across
top-level folders. Within a single module, sibling layers use relative imports
(`../services`, `../repositories`, `../entities`, `../validators`).

```
src/
├── main.ts                    ← bootstrap: NestFactory + Fastify adapter, global prefix, filters, swagger, workers
├── app.module.ts              ← root @Module: imports feature modules, global APP_GUARD providers
├── health.module.ts           ← @Public health/live/ready controller + module
├── configs/                   ← env (Zod), database (TypeORM DataSource), redis, kafka, rabbitmq
├── database/
│   ├── migrate.ts / seed.ts   ← runners
│   ├── migrations/*.sql       ← numbered, forward-only
│   └── seeds/
├── events/                    ← event.service, event.topics, publishers/, subscribers/
├── queues/                    ← queue.service, queue.names
├── modules/<name>-module/     ← one folder per domain module (see Module shape)
└── shared/
    ├── guards/                ← jwt-auth.guard, permission.guard (registered globally via APP_GUARD)
    ├── filters/               ← app-exception.filter (AppError → localized JSON envelope)
    ├── interceptors/          ← logging.interceptor
    ├── pipes/                 ← zod-validation.pipe
    ├── decorators/            ← public, current-user, permissions, require-permissions
    ├── providers/             ← email, sms, storage, stripe, telegram, realtime, cache, cron
    ├── utils/                 ← logger, response, transaction, crypto, bcrypt, idempotency, readiness
    ├── constants/             ← errors, roles, status
    ├── errors/                ← app.error
    ├── i18n/                  ← translator, locales, messages
    ├── outbox/                ← outbox.repository, outbox.sweeper
    ├── cache/                 ← cache.service
    ├── types/                 ← api.types, i18n.types, provider.types
    └── validators/            ← pagination

Dockerfile                     ← multi-stage: development / builder / production
docker/
├── compose/                   ← docker-compose.{dev,images,staging,production}.yml
├── environments/              ← postgres.env, redis.env, kafka.env, rabbitmq.env
└── images/                    ← postgres/, redis/, kafka/, rabbitmq/, nginx/ (Dockerfile + conf each)
```

### Module shape (every `modules/<name>-module/`)

```
<name>.module.ts   ← @Module: declares controllers; logic is functional providers/services
controllers/       ← @Controller classes; thin: parse → validate (ZodValidationPipe) → call service → return envelope
services/          ← business logic (functional exports)
repositories/      ← raw parameterized SQL only (dataSource.query / QueryRunner)
entities/          ← TS interfaces / TypeORM entities for DB row shapes
validators/        ← Zod schemas (+ inferred DTO types)
subscribers/       ← Kafka event consumers (optional)
queue/             ← RabbitMQ workers (optional)
webhooks/ utils/   ← optional, as needed
tests/
```

Every file a Builder creates must fit this tree. New top-level folders require
developer approval first.

## Boundary rules (HARD)

1. Controllers stay thin — parse, validate (`@Body(new ZodValidationPipe(Schema))`),
   delegate to a service, return the envelope. No business logic.
2. Business logic lives in services; **all SQL lives in repositories** (raw
   parameterized `dataSource.query(text, params)` / `QueryRunner`, never string-built).
3. No raw DB rows returned to the client — map to response types via the envelope.
4. Modules do not import each other's repositories directly — cross-module work goes
   through Kafka events or shared providers. (Service-to-service `@modules/*` calls
   exist where the reference uses them; new coupling needs approval.)
5. Controllers self-prefix via `@Controller('<path>')`; the app sets the global
   prefix `api/v1` in `main.ts`. Modules are registered in `app.module.ts`.
6. Never mutate data structures — return new objects (immutability everywhere).
7. Multi-write operations run inside a transaction (`shared/utils/transaction.ts` /
   a TypeORM `QueryRunner`).

## Cross-cutting invariants

- **Env validated at boot** with Zod (`configs/env.ts`); invalid env → `process.exit(1)`.
- **Secrets ≥ 32 chars** (`JWT_SECRET`, `JWT_REFRESH_SECRET`, `SESSION_TOKEN_SECRET`) —
  enforced by the schema.
- **Global guards** via `APP_GUARD` in `app.module.ts`: `JwtAuthGuard` then
  `PermissionGuard`. Routes opt out with `@Public()`.
- **Migrations** numbered, forward-only, idempotent; `uuid_generate_v4()` PKs;
  `TIMESTAMPTZ` timestamps; soft deletes via `deleted_at`.
- **Graceful shutdown** via `app.enableShutdownHooks()` (drains HTTP → workers → pool).
- **Health endpoints**: `/health` + `/health/live` (liveness), `/health/ready`
  (readiness).
- **Response envelope** (`shared/types/api.types.ts`, emitted via `shared/utils/response.ts`):
  - success: `{ success: true, data, meta? }`
  - error: `{ success: false, error: { code, message, fields? } }`
  - paginated: `data` is the items array, `meta: { page, limit, total, totalPages }`
- All user-facing strings go through i18n (`shared/i18n`).
- **Docker networking** — two dev modes share one named Docker network:
  (a) **full stack** (`docker/compose/docker-compose.dev.yml` runs app + Postgres + Redis
  + Kafka + RabbitMQ) and (b) **infra-only** (`docker/compose/docker-compose.images.yml`
  runs just the infra; the app runs on the host via `pnpm run start:dev`). The app
  **inside** Docker reaches infra by **Compose service name as host — never `localhost`**
  (`DATABASE_URL=postgresql://…@postgres:5432/<db>`, `REDIS_URL=redis://redis:6379`,
  `KAFKA_BROKERS=kafka:9092` internal listener, `RABBITMQ_URL=amqp://rabbitmq:5672`). The
  app **on the host** against infra-only Docker uses `localhost` + published ports.
  `.env.example` documents both forms.

## Decisions log

Locked decisions agents must not re-litigate.

- **NestJS-native request layer** — guards/filters/interceptors/pipes/decorators and
  `@Controller`/`@Module`; globals via `APP_GUARD`/`APP_FILTER`/`APP_INTERCEPTOR`.
- **Fastify adapter** over Express — for throughput; a content-type parser preserves
  the raw body for Stripe webhook signature verification.
- **Raw SQL over ORM mapping** — TypeORM is used only as a connection/`DataSource`;
  repositories run raw parameterized queries. Migrations are raw `.sql`.
- **Events publish directly to Kafka** — publishers call `eventService.publish()` →
  `producer.send()` (`events/event.service.ts`). A transactional outbox
  (`shared/outbox/*` + `domain_events` migration 023) is scaffolded but NOT wired,
  so there is currently no atomic commit-and-publish guarantee — treat event publish
  as best-effort after the DB write.
- **Build = `tsc`, run = `node dist/src/main.js`** — never run TypeScript directly in prod;
  decorator metadata must be emitted for DI.
- **Modular monolith** — one deployable, domain modules isolated by folder + event
  boundaries (not separate services).
- **One shared Docker network; service-name hosts in-container** — every container
  joins one named network declared in the Compose file; the in-Docker app addresses infra
  by Compose service name (`postgres`/`redis`/`kafka`/`rabbitmq`), never `localhost`. Host
  runs use `localhost` + published ports. Both env forms are documented in `.env.example`.
