# Feature 01 — Backend Setup & Scaffold

- Feature ID: FEAT-01
- Status: todo
- Depends on: none (this is the foundation — every other feature depends on it)
- App: `nestjs-monolith-api`

> Source of truth for the project scaffold. Build it with "build FEAT-01"; `/review 01` records what works. No feature module may
> start until this feature is built and the app boots clean.

## Goal

Stand up the API as a runnable **NestJS modular monolith on the Fastify
adapter**: validate env at boot with Zod, connect Postgres + Redis + Kafka +
RabbitMQ, run forward-only raw SQL migrations, expose health + Swagger, and
prove the app builds (`tsc`) and boots (`node dist/src/main.js`) clean with all
six domain modules registered.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `pnpm install` succeeds against a single committed lockfile.
- [ ] `.env.local` created from `.env.example` with real secrets (gitignored, never committed); `.env.example` mirrors every canonical key with placeholders.
- [ ] `configs/env.ts` validates all required vars with Zod at boot and `process.exit(1)` on any missing/invalid key; `JWT_SECRET`/`JWT_REFRESH_SECRET`/`SESSION_TOKEN_SECRET` rejected if < 32 chars.
- [ ] `.gitignore` excludes `.env.local` and `.env*.local`.
- [ ] `docker compose` (dev/images) brings up Postgres + Redis + Kafka + RabbitMQ locally.
- [ ] The Compose file declares one shared named network and attaches every container; the in-Docker app addresses infra by Compose service name (`postgres`/`redis`/`kafka`/`rabbitmq`, never `localhost`), while host runs use `localhost` + published ports — both env forms documented in `.env.example`.
- [ ] `pnpm run db:migrate` applies all forward-only migrations clean against a fresh DB; re-running is idempotent.
- [ ] DB pool, Redis, Kafka, and RabbitMQ clients connect on boot with no errors.
- [ ] All six domain modules are registered in `app.module.ts` and the app boots clean.
- [ ] Global `api/v1` prefix, global `JwtAuthGuard` + `PermissionGuard`, and global `AppExceptionFilter` are wired.
- [ ] `GET /health`, `/health/live`, `/health/ready` return 200; Swagger renders at `/api/docs`.
- [ ] `pnpm run build` exits 0; `pnpm start` boots via `node dist/src/main.js` with no runtime errors in the first 5 seconds.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Modules registered at boot (all six)

The template ships six domain modules, all registered in `app.module.ts`:

| Module       | Status in template          | This feature's action |
| ------------ | --------------------------- | --------------------- |
| identity     | implemented + tested        | register; built in FEAT-02 |
| message      | implemented + tested        | register; built in FEAT-07 |
| audit        | implemented + tested        | register; built in FEAT-04 |
| analytic     | scaffold (code, no full wiring) | register; built out in FEAT-03 |
| notification | scaffold                    | register; built out in FEAT-06 |
| payment      | scaffold (no tests)         | register; built out in FEAT-05 |

### Environment variables (canonical keys)

Authoritative env KEYS validated by `configs/env.ts`. Non-secret defaults shown;
**secret values live only in `.env.local` (gitignored) — never commit them.**
`.env.example` mirrors these keys with empty/placeholder values.

```
# App
NODE_ENV=development
APP_NAME=nestjs-monolith-api
APP_PORT=8080
APP_LOG_LEVEL=info
APP_URL=http://localhost:3000
API_URL=http://localhost:8080
APP_CORS_ORIGINS=http://localhost:3000
SWAGGER_ENABLED=true

# Database
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
DB_POOL_MIN=2
DB_POOL_MAX=10

# Brokers
REDIS_URL=redis://:redis@localhost:6379
KAFKA_BROKERS=localhost:9094
KAFKA_CLIENT_ID=nestjs-monolith-api
KAFKA_GROUP_ID=nestjs-monolith-api
RABBITMQ_URL=amqp://rabbitmq:rabbitmq@localhost:5672

# JWT (access + refresh; TTLs in seconds — 900 = 15m, 604800 = 7d). Secrets ≥ 32 chars.
JWT_SECRET=<secret ≥32 → .env.local>
JWT_REFRESH_SECRET=<secret ≥32 → .env.local>
JWT_EXPIRES_TTL=900
JWT_REFRESH_EXPIRES_TTL=604800
SESSION_TOKEN_SECRET=<secret ≥32 → .env.local>

# Google OAuth (callback gated by OAUTH_CALLBACK_SECRET; unset = endpoint disabled)
GOOGLE_OAUTH_CLIENT_ID=<secret → .env.local>
GOOGLE_OAUTH_CLIENT_SECRET=<secret → .env.local>
GOOGLE_OAUTH_REDIRECT_URI=http://localhost:8080/api/v1/oauth/google/callback
OAUTH_CALLBACK_SECRET=<secret → .env.local>

# Stripe (raw webhook body required for signature verification)
STRIPE_PUBLISHABLE_KEY=<secret → .env.local>
STRIPE_SECRET_KEY=<secret → .env.local>
STRIPE_WEBHOOK_SECRET=<secret → .env.local>

# Email (SMTP)
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=<secret → .env.local>
SMTP_PASS=<secret → .env.local>
SMTP_FROM=noreply@example.com

# SMS provider
SMS_API_KEY=<secret → .env.local>
SMS_API_SECRET=<secret → .env.local>

# Telegram bot (webhook secret-token header verified)
TELEGRAM_BOT_TOKEN=<secret → .env.local>
TELEGRAM_BOT_USERNAME=<bot username>
TELEGRAM_WEBHOOK_SECRET=<secret → .env.local>

# Cloudinary
CLOUDINARY_CLOUD_NAME=<value>
CLOUDINARY_API_KEY=<secret → .env.local>
CLOUDINARY_API_SECRET=<secret → .env.local>
```

### Database tables (created by template migrations 001–023)

Roles/permissions/RBAC (`roles`, `permissions`, `role_permissions`), identity
(`users`, `avatars`, `sessions`, `devices`, `verification_tokens`,
`oauth_accounts`, `two_factor_auth`, `security_settings`), domain tables
(`messages`, `notifications`, `notification_preferences`, `audit_logs`,
`security_alerts`, `analytics_events`, `analytics_metrics`, `payments`,
`invoices`), indexes (`020`), and event plumbing (`processed_events` for consumer
idempotency, plus `domain_events` (mig 023) for the scaffolded-but-unwired outbox).

## Notes

### Stack (locked — from the reference template)

| Layer            | Choice                                                                       |
| ---------------- | ---------------------------------------------------------------------------- |
| Runtime          | Node.js ≥ 20 (`node:20-alpine`)                                              |
| Framework        | NestJS 10 + **Fastify** adapter (`@nestjs/platform-fastify`)                 |
| Language         | TypeScript 5.7 (strict, ES2022, `module: commonjs`, decorators + metadata)  |
| Database         | PostgreSQL 16 via **TypeORM `DataSource`** as a query runner (`dataSource.query`) — raw parameterized SQL only |
| Migrations       | Numbered forward-only `.sql` files + `migrate.ts` runner (tracked in a `migrations` table) |
| Cache / sessions | Redis 7 (`ioredis`)                                                          |
| Events           | Kafka 3.9 (`kafkajs`) — direct `producer.send()` publish; outbox scaffolded (`shared/outbox/*`, mig 023) but NOT wired |
| Job queue        | RabbitMQ 4.1 (`amqplib`)                                                     |
| Scheduling       | `@nestjs/schedule` `ScheduleModule.forRoot()` imported; analytics rollup uses custom `shared/providers/cron.provider` (croner), NOT wired at boot (see FEAT-03) |
| Realtime         | WebSocket push via the `ws` library (`shared/providers/realtime.provider.ts`) — NOT socket.io |
| Validation       | Zod via a `ZodValidationPipe`; env validated with Zod                       |
| Auth primitives  | `jsonwebtoken` (access + refresh), `bcryptjs` password hashing (`shared/utils/bcrypt.ts`, SALT_ROUNDS=12), `otplib` (2FA) |
| SMS provider     | generic HTTP gateway via `fetch` (`SMS_API_KEY`/`SMS_API_SECRET`) — NOT the Twilio SDK |
| Logging          | `pino` via `nestjs-pino` (`pino-pretty` in dev)                             |
| API docs         | `@nestjs/swagger` (`/api/docs`)                                             |
| Integrations     | Stripe, Cloudinary, Nodemailer (SMTP), Telegram, PDFKit, QRCode             |
| Testing          | Jest + ts-jest (`@nestjs/testing`)                                          |
| Tooling          | ESLint + Prettier + Husky + lint-staged                                     |
| Build            | `tsc -p tsconfig.json` → `dist/`; run `node dist/src/main.js`               |

Package manager: **pnpm** (real-infra tests run via `pnpm test`). One lockfile;
do not mix package managers.

### Folder structure (HARD CONTRACT)

TypeScript path aliases (`tsconfig.json` `paths`, resolved at build by `tsc` and
in dev/tests by `tsconfig-paths`): `@/*`, `@configs/*`, `@modules/*`,
`@shared/*`, `@events/*`, `@queues/*`, `@database/*`. Use them across top-level
folders; sibling layers within a module use relative imports.

```
src/
├── main.ts                 ← bootstrap: NestFactory + Fastify adapter, global prefix api/v1,
│                              global filter, swagger, raw-body parser, shutdown hooks, workers
├── app.module.ts           ← root @Module: imports the 6 feature modules; global APP_GUARD providers
├── health.module.ts        ← @Public liveness/readiness (GET /health, /health/live, /health/ready)
├── configs/                ← env.ts (Zod) · database.ts (TypeORM DataSource) · redis.ts · kafka.ts · rabbitmq.ts · swagger.ts
├── database/               ← migrate.ts · seed.ts · migrations/NNN_*.sql · seeds/
├── events/                 ← event.service.ts · event.topics.ts · publishers/ · subscribers/
├── queues/                 ← queue.service.ts · queue.names.ts
├── modules/<name>-module/  ← one folder per domain module (controllers/services/repositories/entities/validators/subscribers/queue/tests)
└── shared/                 ← guards · filters · interceptors · pipes · decorators · providers · utils
                              constants · errors · i18n · outbox · cache · types · validators
Dockerfile                  ← multi-stage: development / builder / production
docker/                     ← compose/ · environments/ · images/ (postgres, redis, kafka, rabbitmq, nginx)
scripts/                    ← deploy.sh · health.sh · rollback.sh · smoke.sh
```

New top-level folders require developer approval.

### Cross-cutting invariants (established here)

- **Env validated at boot** with Zod (`configs/env.ts`); invalid/missing env →
  `process.exit(1)`. Secrets `JWT_SECRET`, `JWT_REFRESH_SECRET`,
  `SESSION_TOKEN_SECRET` enforced **≥ 32 chars** by the schema.
- **Global guards** via `APP_GUARD` in `app.module.ts`: `JwtAuthGuard` then
  `PermissionGuard` (allowlist model). Routes opt out with `@Public()`.
- **Global filter** `AppExceptionFilter` maps `AppError` → localized JSON
  envelope `{ success:false, error:{ code, message, fields? } }`.
- **Global prefix** `api/v1` set in `main.ts`; controllers self-prefix.
- **Migrations** numbered, forward-only, idempotent; `uuid_generate_v4()` PKs,
  `TIMESTAMPTZ` timestamps, soft deletes via `deleted_at`.
- **Graceful shutdown** via `app.enableShutdownHooks()` (drains HTTP → workers → pool).
- **Raw-body preserved** for the Stripe webhook (Fastify content-type parser).
- **Docker networking** — two dev modes share one named Docker network:
  full stack (`docker/compose/docker-compose.dev.yml` runs app + Postgres + Redis +
  Kafka + RabbitMQ) and infra-only (`docker/compose/docker-compose.images.yml` runs
  just the infra while the app runs on the host via `pnpm run start:dev`). The app
  **inside** Docker reaches infra by **Compose service name as host — never `localhost`**
  (`DATABASE_URL=…@postgres:5432/<db>`, `REDIS_URL=redis://redis:6379`,
  `KAFKA_BROKERS=kafka:9092` internal listener, `RABBITMQ_URL=amqp://rabbitmq:5672`);
  the app **on the host** against infra-only Docker uses `localhost` + published ports.
  The Compose file declares the shared network and attaches every container;
  `.env.example` documents both forms.
- All user-facing strings localized through `shared/i18n`.

### Commands

- Dev: `pnpm run start:dev` · Build: `pnpm run build` · Start: `pnpm start` (`node dist/src/main.js`)
- Lint: `pnpm run lint` · Typecheck: `pnpm run typecheck` · Test: `pnpm test`
- Migrate: `pnpm run db:migrate` · Seed: `pnpm run db:seed`
- Infra only: `docker compose -f docker/compose/docker-compose.images.yml up`

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
