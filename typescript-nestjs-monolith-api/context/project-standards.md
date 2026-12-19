# Project Standards

Implementation rules for all code. Derived from the `typescript-nestjs-monolith-api`
reference. Backend-only project — UI rules do not apply. Treat as locked.

## Engineering mindset

1. **Think first** — read the feature file and relevant context before writing code.
2. **Scope is sacred** — build what the capability says; nothing more, nothing less.
3. **Every change is verifiable** — if it can't be tested or observed, it isn't done.
4. **Clean over clever** — boring, readable code wins.
5. **One thing at a time** — never mix refactoring with feature work.
6. **Failures are expected** — handle errors as first-class flow.
7. **Fix root causes** — never patch symptoms or wrap broken code.

## Write the smallest complete change

Adapted from Ponytail by DietrichGebert (MIT) — https://github.com/DietrichGebert/ponytail.

Before writing, list every place the change must reach (callers, tests, fixtures, config,
exports). Then take the first option that fully works:

1. Does it need to exist? Skip features, options and flexibility nobody asked for — and name
   what you skipped in one line.
2. Already in this codebase (a helper, component, service, pattern)? Use it the way the
   surrounding code does.
3. The standard library or a platform feature? Use it — unless the project has its own.
4. An installed dependency? Use it. Never add a dependency for a few lines.
5. Otherwise: the minimum code that works — no wrapper, abstraction, config or "for later"
   code nobody asked for. Deleting beats adding.

Be lazy about the solution, never about the change itself. **Never cut:** validation at trust
boundaries, error handling that prevents data loss, security, accessibility, tests for
non-trivial logic, anything the developer asked for.

A known limit taken on purpose gets one comment where it lives:
`shortcut: <the limit>, <when to upgrade>` (e.g. `// shortcut: no rate limit, add before public
launch`). `kit_check.py --debt` lists them all.

## TypeScript & NestJS

- Strict mode (`strict: true`); `experimentalDecorators` + `emitDecoratorMetadata`
  are on (required for DI) — never disable them.
- No `any` — use precise types or `unknown` + narrowing. No `as` to silence errors.
- `module: commonjs` / ES2022. Use the path aliases (`@configs/*`, `@modules/*`,
  `@shared/*`, `@events/*`, `@queues/*`, `@database/*`) for cross-folder imports;
  within a module use relative sibling imports (`../services`, `../repositories`).
- Explicit return types on exported functions.
- Validate all external input (body, params, query) with Zod via `ZodValidationPipe`
  at the boundary.
- Decorators are the request layer: `@Controller`, `@Get/@Post/...`, `@Body`, `@Param`,
  `@Query`, `@HttpCode`, `@Public`, `@CurrentUser`, `@RequirePermissions`. Cross-cutting
  concerns are guards/filters/interceptors/pipes — not inline controller code.

## Layered module rules

- **Controllers** thin: parse request → validate (`@Body(new ZodValidationPipe(Schema))`)
  → call a service → return a response helper result. No business logic, no SQL.
- **Services** hold business logic, exported as functions. They orchestrate
  repositories, providers, and transactions.
- **Repositories** own all SQL — raw parameterized `dataSource.query(text, params)`
  (or a `QueryRunner` inside a transaction). No SQL anywhere else. Never interpolate
  values into SQL strings; bridge prefixed model fields via column aliasing.
- **Entities** are plain TS interfaces for row shapes — no behavior.
- **Validators** are Zod schemas, one per input surface (export the inferred DTO type).

## Responses & errors

- Every response uses the shared helpers (`shared/utils/response.ts`):
  `successResponse` / `createdResponse` / `paginatedResponse` (+ `paginate`). Controllers
  return objects directly (Fastify adapter) — no manual `reply`.
- Errors flow through `AppError` (`shared/errors/app.error.ts`) and the global
  `AppExceptionFilter` (registered in `main.ts`). Never send ad-hoc error shapes.
- Never leak internals (stack traces, SQL, secrets) in responses; log full context
  server-side via `pino` (prefix the log with the operation).
- No empty catch blocks; expected failures (validation, not-found, conflict) are flow.

## Async wiring

- Async controller methods are awaited by Nest; rejections reach `AppExceptionFilter`.
- Multi-write operations run inside a transaction (`shared/utils/transaction.ts` /
  TypeORM `QueryRunner`).
- Emit domain events via `eventService.publish()` → `producer.send()` (direct Kafka
  publish, best-effort after the DB write). The transactional outbox (`shared/outbox/*`)
  is scaffolded but NOT wired, so there is no atomic commit-and-publish guarantee yet.
- Background workers/subscribers start at boot; under `NODE_ENV=test` they stay off.
  Scheduling: `@nestjs/schedule` `ScheduleModule.forRoot()` is imported, but the
  analytics rollup cron uses the custom `shared/providers/cron.provider` (croner) and is
  NOT wired at boot (see FEAT-03).

## Database

- Migrations are numbered (`NNN_description.sql`), forward-only, idempotent, and
  tracked in the `migrations` table. Schema changes go through migrations only.
- `uuid_generate_v4()` PKs; `TIMESTAMPTZ` for all timestamps; `created_at`/`updated_at`
  on every table; soft delete via `deleted_at` where applicable.

## Local dev & Docker networking

- Two dev modes: **full stack in Docker** (`docker compose -f docker/compose/docker-compose.dev.yml up`
  runs app + Postgres + Redis + Kafka + RabbitMQ) or **infra-only**
  (`docker compose -f docker/compose/docker-compose.images.yml up` runs just the infra
  while the app runs on the host via `pnpm run start:dev`).
- All containers join one shared named Docker network (declared in the Compose file,
  attached to every container). The app **inside** Docker reaches infra by **Compose
  service name as host — never `localhost`**: `DATABASE_URL=postgresql://…@postgres:5432/<db>`,
  `REDIS_URL=redis://redis:6379`, `KAFKA_BROKERS=kafka:9092` (internal listener),
  `RABBITMQ_URL=amqp://rabbitmq:5672`.
- The app **on the host** against infra-only Docker uses `localhost` + published ports.
- `.env.example` documents both forms so either mode boots without edits.

## Security

- Secrets only via env (validated by Zod at boot); secrets ≥ 32 chars. Never hardcode.
- `bcryptjs` for password hashing (`shared/utils/bcrypt.ts`, SALT_ROUNDS=12 — `argon2` is in package.json but unused); JWT for access/refresh; `otplib` for 2FA.
- Security is applied globally in `main.ts` (`@fastify/helmet`, CORS) and via global
  `APP_GUARD`s (`JwtAuthGuard`, `PermissionGuard`); protected routes carry
  `@RequirePermissions()`, public ones carry `@Public()`.
- Stripe/Telegram webhook bodies stay raw for signature verification (`rawBody`).
- Never log tokens, passwords, or PII.

## i18n

- All user-facing strings resolve through `shared/i18n` — no hardcoded message text in
  responses.

## Testing

- **Where tests live (HARD):** every test file goes in `test/` (`main`, `app`, `setup`, `helpers`, `e2e/`), at the path that
  mirrors its source file — see `context/architecture.md` → **Test structure**. Never beside a
  source file, never inside a module/feature folder. `setup` keeps the suite
  self-contained: tests run on a clean checkout with no developer `.env`.
- Jest for unit/integration; new behavior ships with a happy-path test plus at least
  one edge/error case. Use `@nestjs/testing` for module-level tests.
- Pre-existing tests stay green; a change that breaks them is not done.

## Comments, TODOs, dependencies

- Comments explain *why*, where the code can't. No TODO/FIXME/HACK without a linked bug or feature.
- Prefer existing dependencies; a new one requires developer approval (note it in the build report).
- Before using any third-party library, load its installed skill if present or verify
  against the installed version's docs — APIs drift, training data goes stale.
