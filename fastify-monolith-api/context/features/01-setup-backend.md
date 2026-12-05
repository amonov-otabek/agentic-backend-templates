# Feature 01 — Backend Setup & Scaffold

- Feature ID: FEAT-01
- Status: todo
- Depends on: none (this is the foundation — every other feature depends on it)
- App: `fastify-monolith-api`

> Source of truth for the project scaffold. Build it with "build FEAT-01"; `/review 01` records what works.
> No feature module may start until this feature is complete.

## Goal

Stand up the API as a runnable **Fastify 5 + TypeScript modular monolith**:
validated env, a connected PostgreSQL with a forward-only migration runner,
Redis / Kafka / RabbitMQ clients, the Fastify request layer (plugins + hooks +
route plugins), health endpoints, Swagger, and a clean build + boot. This is the
first thing built — not identity.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `configs/env.ts` validates all required keys at boot with Zod; missing/invalid env or any secret < 32 chars → `process.exit(1)`.
- [ ] `.env.local` (gitignored) holds real secrets; `.env.example` mirrors every key with placeholders; `.gitignore` excludes `.env.local` / `.env*.local`.
- [ ] `pnpm install` succeeds; one lockfile (`pnpm-lock.yaml`).
- [ ] `pnpm run db:migrate` applies all template migrations clean against a fresh Postgres; re-running is idempotent (tracked in `migrations`).
- [ ] pg Pool, Redis, Kafka, and RabbitMQ clients connect on boot with no errors; pool honors `DB_POOL_MIN`/`DB_POOL_MAX`.
- [ ] `buildApp()` registers global error + not-found handlers, the security/rate-limit/user/ws plugins, and the auth/permission/request-logger hooks before module plugins.
- [ ] All six domain module plugins are registered in `server.ts` under `{ prefix: '/api/v1' }` and self-prefix their sub-routes.
- [ ] `GET /health` and `/health/live` return 200; `/health/ready` probes Postgres/Redis/Kafka/RabbitMQ and returns 503 if any is down.
- [ ] Swagger UI renders at `/api/docs` when `SWAGGER_ENABLED=true`.
- [ ] Graceful shutdown drains `app.close()` → outbox sweeper → pg pool → redis with a 15s force-exit guard.
- [ ] `docker compose -f docker/compose/docker-compose.dev.yml up` brings up app + infra; `docker-compose.images.yml` brings up infra only.
- [ ] Compose files declare one shared named network and attach every container; the dockerized app reaches infra by Compose service name (`postgres`/`redis`/`kafka`/`rabbitmq`), never `localhost`, while the host-run app uses `localhost` + published ports — both forms documented in `.env.example`.
- [ ] `pnpm run build` exits 0; `pnpm start` boots with no runtime errors in the first 5 seconds.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Modules registered at boot

Six domain modules ship in the template; setup registers all six in `server.ts`
under `{ prefix: '/api/v1' }`.

| Module | State after this feature | Owned by |
| --- | --- | --- |
| identity | present — built out in FEAT-02 | FEAT-02 |
| message | present — implemented | FEAT-07 |
| audit | present — implemented | FEAT-04 |
| analytic | present — **scaffold to build out** | FEAT-03 |
| notification | present — **scaffold to build out** | FEAT-06 |
| payment | present — **scaffold to build out** | FEAT-05 |

### Environment variables (canonical keys, validated by `configs/env.ts`)

Non-secret defaults shown. **Secret values live only in `.env.local` (gitignored);
`.env.example` mirrors every key with empty/placeholder values.** Secrets
(JWT access/refresh, session token) must be **>= 32 chars** or the schema rejects
them and the process exits.

```
# App (defaults shown match configs/env.ts)
NODE_ENV=development
APP_NAME=fastify-monolith-api
APP_PORT=3000
APP_LOG_LEVEL=info
APP_URL=http://localhost:5173
API_URL=http://localhost:3000
APP_CORS_ORIGINS=http://localhost:5173
SWAGGER_ENABLED=true

# Database
DATABASE_URL=<secret → .env.local>
DB_POOL_MIN=2
DB_POOL_MAX=10

# Brokers
REDIS_URL=redis://localhost:6379    # required — no default in env.ts
KAFKA_BROKERS=localhost:9094
KAFKA_CLIENT_ID=fastify-monolith-api
KAFKA_GROUP_ID=fastify-monolith-api
RABBITMQ_URL=<secret → .env.local>

# JWT (TTLs in seconds: 900 = 15m, 604800 = 7d)
JWT_SECRET=<secret >=32 chars → .env.local>
JWT_REFRESH_SECRET=<secret >=32 chars → .env.local>
JWT_EXPIRES_TTL=900
JWT_REFRESH_EXPIRES_TTL=604800
SESSION_TOKEN_SECRET=<secret >=32 chars → .env.local>

# Google OAuth
GOOGLE_OAUTH_CLIENT_ID=<secret → .env.local>
GOOGLE_OAUTH_CLIENT_SECRET=<secret → .env.local>
GOOGLE_OAUTH_REDIRECT_URI=http://localhost:3000/api/v1/oauth/google/callback
OAUTH_CALLBACK_SECRET=<secret → .env.local>   # gates POST /oauth/callback; unset = disabled

# Email (Nodemailer SMTP)
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=<secret → .env.local>
SMTP_PASS=<secret → .env.local>
SMTP_FROM=noreply@example.com

# SMS (Twilio)
SMS_API_KEY=<secret → .env.local>
SMS_API_SECRET=<secret → .env.local>

# Telegram bot
TELEGRAM_BOT_TOKEN=<secret → .env.local>
TELEGRAM_BOT_USERNAME=examplebot
TELEGRAM_WEBHOOK_SECRET=<secret → .env.local>

# Stripe
STRIPE_PUBLISHABLE_KEY=<secret → .env.local>
STRIPE_SECRET_KEY=<secret → .env.local>
STRIPE_WEBHOOK_SECRET=<secret → .env.local>

# Cloudinary
CLOUDINARY_CLOUD_NAME=<secret → .env.local>
CLOUDINARY_API_KEY=<secret → .env.local>
CLOUDINARY_API_SECRET=<secret → .env.local>
```

### Database tables

Setup runs the full migration set (forward-only `.sql`, tracked in a `migrations`
table; `uuid_generate_v4()` PKs, `TIMESTAMPTZ` timestamps, soft deletes via
`deleted_at`). The template ships migrations `001`–`023`, which create the identity
tables (roles, permissions, role_permissions, users, avatars, sessions, devices,
verification_tokens, oauth_accounts, two_factor_auth, security_settings), the
per-module tables (messages, notifications, audit_logs, security_alerts,
analytics_events, analytics_metrics, payments, invoices, notification_preferences),
plus indexes and the event-infra tables `processed_events` (consumer dedupe) and
`domain_events` (the outbox table, used only by the subset of events routed through
the outbox). Module-specific schemas are owned by their feature specs.

### Events

- Kafka via `events/event.service.ts`; topics grouped by aggregate in
  `events/event.topics.ts` (only `user.events` and `payment.events`, catch-all `app.events`).
  Event names are **PascalCase** (e.g. `UserSignedUp`, `PaymentConfirmed`) — not dotted.
- **Partial transactional outbox**: the `domain_events` table + `shared/outbox/*`
  (repository + sweeper, started in `server.ts`) exist, but only a subset of events
  flow through them (`UserSignedUp`, `PaymentConfirmed`, `PaymentRefunded`). Every other
  event publishes directly to Kafka via `eventService.publish(...)`. Do not assume a
  blanket commit-atomicity guarantee.
- **Idempotency**: Kafka consumers dedupe via `processed_events`.
- This feature only stands up the plumbing (service, topics, sweeper, tables) — no
  domain events are emitted yet.

## Notes

### Stack (locked — from `context/architecture.md`)

| Layer | Choice |
| --- | --- |
| Runtime | Node.js >= 20 (`node:20-alpine`) |
| Language | TypeScript 5.3 — strict, ES2022, `module: Node16` |
| Web framework | Fastify 5 (`fastify-plugin` plugins, lifecycle hooks, route plugins) |
| Database | PostgreSQL 16 via `pg` Pool (raw parameterized SQL — **no ORM**) |
| Migrations | numbered forward-only `.sql` files, tracked in a `migrations` table |
| Cache / sessions | Redis 7 via `ioredis` |
| Events | Kafka 3.9 via `kafkajs` (+ a **partial** transactional outbox — see Events) |
| Job queue | RabbitMQ 4.1 via `amqplib` (the email/SMS worker). `bullmq` is installed but no BullMQ/Redis job queue is wired up |
| Realtime | `@fastify/websocket` (JWT-authed `/ws` upgrade) |
| Validation | Zod (input + env) |
| Auth primitives | `jsonwebtoken` (access+refresh), `bcryptjs`, `otplib` (2FA) |
| Logging | `pino` (+ `pino-pretty` in dev) |
| API docs | `@fastify/swagger` + `@fastify/swagger-ui` (`/api/docs`) |
| HTTP plumbing | `@fastify/cors`, `@fastify/helmet`, `@fastify/rate-limit`, `@fastify/cookie`, `@fastify/compress`, `@fastify/multipart` |
| Integrations | Stripe, Cloudinary, Nodemailer (SMTP), Twilio (SMS), Telegram, PDFKit, sharp |
| Scheduler | `croner` (in-process cron via `cronProvider`) |
| Testing | Vitest (`app.inject()`), Playwright (e2e) |
| Build | `tsc` + `tsc-alias` (resolves path aliases) |

Package manager: **pnpm** is canonical (`pnpm-lock.yaml` is the committed lockfile;
CI runs `pnpm install --frozen-lockfile`). Do not mix package managers — one lockfile.

### Folder structure (HARD CONTRACT)

TypeScript path aliases (tsconfig): `@/*`, `@configs/*`, `@modules/*`,
`@shared/*`, `@events/*`, `@database/*`.

```
src/
├── server.ts                  ← bootstrap: buildApp() + start() + graceful shutdown
├── configs/                   ← env (Zod) · database (pg Pool) · redis · kafka · rabbitmq · swagger
├── database/
│   ├── database.ts            ← runMigrations() (idempotent, tracked)
│   ├── migrate.ts / seed.ts   ← runners
│   ├── migrations/*.sql       ← numbered, forward-only
│   └── seeds/
├── events/                    ← event.service · event.topics · publishers/ · subscribers/
├── queues/                    ← queue.service · queue.names
├── modules/<name>-module/     ← one folder per domain module (see Module shape)
└── shared/
    ├── hooks/                 ← auth · permission · request-logger (Fastify lifecycle hooks)
    ├── plugins/               ← security · rate-limit · user · ws (fastify-plugin wrappers)
    ├── providers/             ← email · sms · storage · stripe · telegram · realtime · cache · cron
    ├── utils/                 ← logger · readiness · response · transaction · validator · bcrypt · crypto · idempotency · invoice-pdf
    ├── constants/             ← errors · roles · status
    ├── errors/ · i18n/ · outbox/ · cache/ · types/ · validators/

Dockerfile                     ← multi-stage: development / builder / production
docker/
├── compose/                   ← docker-compose.{dev,images,staging,production}.yml
├── environments/              ← postgres.env · redis.env · kafka.env · rabbitmq.env
└── images/                    ← postgres/ · redis/ · kafka/ · rabbitmq/ · nginx/
scripts/                       ← deploy.sh · health.sh   (only these two — no rollback.sh / smoke.sh)
.github/workflows/             ← ci-checking.yml · cd-staging.yml · cd-production.yml
```

#### Module shape (every `modules/<name>-module/`)

```
<name>.module.ts   ← plugin aggregator; registers sub-route plugins with self-prefixes (e.g. /auth)
routes/            ← Fastify route plugins (async (app) => { app.<verb>(path, { schema }, handler) })
controllers/       ← thin: parse → validate → call service → send response
services/          ← business logic (functional exports)
repositories/      ← raw parameterized SQL only
models/            ← TS interfaces for DB row shapes
validators/        ← Zod schemas
subscribers/       ← Kafka event consumers (optional)
queue/             ← queue workers (optional)
jobs/ webhooks/ utils/   ← optional, as needed
```

Tests do not live in the module — they go in root `test/modules/<name>-module/`
(see `context/architecture.md` → Test structure).

### Docker & local dev

Two dev modes ship: **full stack in Docker** (`docker/compose/docker-compose.dev.yml`
runs app + Postgres + Redis + Kafka + RabbitMQ) and **infra-only**
(`docker/compose/docker-compose.images.yml` runs just infra while the app runs on the
host via `pnpm dev`). All containers join one shared named Docker network. The
dockerized app addresses infra by **Compose service name as host — never `localhost`**:
`DATABASE_URL=postgresql://…@postgres:5432/<db>`, `REDIS_URL=redis://redis:6379`,
`KAFKA_BROKERS=kafka:9092` (internal listener), `RABBITMQ_URL=amqp://rabbitmq:5672`.
The host-run app uses `localhost` + published ports instead. `.env.example` documents
both forms; each Compose file declares the shared network and attaches every container.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
