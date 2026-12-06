# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for agents — the gates reject violations. Derived from the
`nestjs-monolith-api` reference template; keep it locked.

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

Build, `/review` and `/solve` run exactly these — keep them accurate.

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

test/                          ← mirrors src/ (see Test structure)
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
```

Every file an agent creates must fit this tree; test files follow
**Test structure** below. New top-level folders require
developer approval first.

## Test structure (HARD)

Every project built from this template uses this exact test layout. Gate 4 fails any change whose test files break any rule below.

```
test/
├── main.spec.ts               ← lifecycle: NestFactory bootstrap, startup, shutdown
├── app.spec.ts                ← HTTP: root API, envelope, filters, guards
├── setup.ts                   ← self-contained test env (jest setupFiles)
├── helpers.ts                 ← fixtures, factories, TestingModule builders
├── configs/                   ← env.spec.ts, database.spec.ts, redis.spec.ts, kafka.spec.ts, …
├── database/                  ← migrate.spec.ts, seed.spec.ts
├── events/  queues/           ← mirror src/events, src/queues
├── modules/<name>-module/     ← mirrors the module: controllers/, services/, repositories/, validators/, …
├── shared/                    ← mirrors src/shared: guards/, filters/, pipes/, providers/, outbox/, …
└── e2e/                       ← app.e2e-spec.ts, <module>.e2e-spec.ts, migrate.e2e-spec.ts
```

Source → spec mapping:

```
src/main.ts                                        → test/main.spec.ts
src/configs/env.ts                                 → test/configs/env.spec.ts
src/modules/auth-module/services/auth.service.ts   → test/modules/auth-module/services/auth.service.spec.ts
src/shared/guards/jwt-auth.guard.ts                → test/shared/guards/jwt-auth.guard.spec.ts
```

1. **One location only.** Every test file lives under `test/` at the project root — never next to a source file, never inside a module/feature folder, never in a second test folder.
2. **Fixed root files — nothing else at the root.** `main.spec.ts` covers lifecycle only: bootstrap, startup, graceful shutdown. `app.spec.ts` covers HTTP-level behavior only: root API, health, response envelope, global error handling, not-found. Build the app from `AppModule` via `@nestjs/testing`. `setup.ts` makes the suite self-contained: test env defaults (`NODE_ENV=test`, 32-char secrets, test DB/Redis URLs), global mocks for external providers, and global before/after hooks (Jest `setupFiles`) — no developer `.env` file is ever required to run tests. `helpers.ts` holds shared fixtures, factories, request builders and mocks — no assertions. Besides these four, the root holds only mirrored folders and `e2e/`.
3. **Mirror the source tree.** Every other spec sits at the path of the file it tests: same folder names, same file name, plus the `.spec.ts` suffix (`*.test.ts` is not used).
4. **One spec per source file.** Moving or renaming a source file moves or renames its spec in the same change.
5. **No catch-all spec.** Logic shared across the app is tested at the mirrored path of the file that owns it — never in a "global" / "misc" / "utils" spec.
6. **Specs import only source code and the helpers file** — never another spec, never a fixture defined inside another spec.
7. **End-to-end tests** live only in `test/e2e/`, named `<area>.e2e-spec.ts`. Unit/integration specs never go there; the e2e folder may hold one `helpers` file of its own (route/bridge mocks, launch fixtures).
8. **Runner config follows the folder.** Jest: `roots: ['<rootDir>/test']`, `testRegex: '.*\.spec\.ts$'` (excluding `test/e2e/`), `setupFiles: ['<rootDir>/test/setup.ts']`, path aliases mapped in `moduleNameMapper`; a separate e2e config matches `test/e2e/**/*.e2e-spec.ts`. Coverage measures `src/`. If the config disagrees with this section, fix the config in the same change.
9. **Same tree in every template.** The root file names (`main`, `app`, `setup`, `helpers`, `e2e/`) are identical across all stacks, so a developer moving between a TS and a Python API finds the same layout. A change to this rule is applied to every template at once.
10. **Legacy layout is drift, not precedent.** If existing code or a feature spec places tests elsewhere (e.g. a module's own `tests/` folder or `*.test.ts` files), new and modified tests still follow this section; moving the old ones is its own change — surface the drift to the developer, never silently mass-move files.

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
