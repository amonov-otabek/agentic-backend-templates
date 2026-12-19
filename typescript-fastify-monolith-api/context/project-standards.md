# Project Standards

Implementation rules for all code. Derived from the `typescript-fastify-monolith-api`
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

## TypeScript

- Strict mode (`strict: true`), `noUnusedLocals`, `noUnusedParameters`,
  `noImplicitReturns`, `noFallthroughCasesInSwitch` all on.
- No `any` — use precise types or `unknown` + narrowing. No `as` to silence errors.
- `module: Node16` / ES2022. Use the path aliases (`@configs/*`, `@modules/*`,
  `@shared/*`, `@events/*`, `@database/*`) — not deep relative `../../..` chains.
- Explicit return types on exported functions.
- Validate all external input (body, params, query) with Zod at the boundary.

## Layered module rules

- **Route handlers** thin: parse request → validate (Zod via `shared/utils/validator`) →
  call a service → send via a response helper. No business logic, no SQL.
- **Services** hold business logic, exported as functions. They orchestrate
  repositories, providers, and transactions.
- **Repositories** own all SQL — raw parameterized `pool.query(text, params)`. No SQL
  anywhere else. Never interpolate values into SQL strings.
- **Models** are plain TS interfaces for row shapes — no behavior.
- **Validators** are Zod schemas, one per input surface.

## Fastify idioms

- A module is a Fastify **plugin** (`async (app: FastifyInstance) => { ... }`). The
  module aggregator registers each sub-route plugin with its own `{ prefix }`.
- Cross-cutting concerns are `fastify-plugin`-wrapped plugins in `shared/plugins/*`
  (security, rate-limit, user decorator, ws) and lifecycle **hooks** in
  `shared/hooks/*` (auth, permission, request-logger).
- Protect routes by adding `app.addHook('preHandler', authenticate)` (and the
  permission hook) inside the route plugin — Fastify routes are public unless a hook
  guards them.
- Every route declares a `schema` (`{ tags, summary, security }`) so Swagger stays in
  sync with the surface.
- Errors propagate by `throw`ing `AppError` subclasses; the global `setErrorHandler`
  in `buildApp` maps them to the localized envelope. Do not hand-build error replies.
- `request.user` is populated by the auth hook and typed via `shared/types/fastify.d.ts`.

## Responses & errors

- Every response uses the shared envelope (`shared/utils/response.ts`):
  `sendSuccess` / `sendCreated` / `sendNoContent` / `sendPaginated` / `sendError`.
- Errors flow through `AppError` (`shared/errors/app.error.ts`) and the central
  `setErrorHandler`. Never send ad-hoc error shapes.
- Never leak internals (stack traces, SQL, secrets) in responses; log full context
  server-side via `pino` (prefix the log with the operation).
- No empty catch blocks; expected failures (validation, not-found, conflict) are flow.

## Async wiring

- Route handlers are `async` — thrown rejections reach the global error handler
  automatically (no `asyncHandler` wrapper needed under Fastify).
- Multi-write operations run inside `withTransaction` (`shared/utils/transaction.ts`).
- Emit domain events via the outbox (publisher writes in the caller's transaction) —
  never publish to Kafka directly from a service mid-transaction.

## Database

- Migrations are numbered (`NNN_description.sql`), forward-only, idempotent, and
  tracked in the `migrations` table. Schema changes go through migrations only.
- `uuid_generate_v4()` PKs; `TIMESTAMPTZ` for all timestamps; `created_at`/`updated_at`
  on every table; soft delete via `deleted_at` where applicable.

## Security

- Secrets only via env (validated by Zod at boot); secrets ≥ 32 chars. Never hardcode.
- `bcryptjs` for password hashing; JWT (`jsonwebtoken`) for access/refresh; `otplib` for 2FA.
- Security plugin (`@fastify/helmet`, `@fastify/cors`, `@fastify/rate-limit`) registered in
  `buildApp`. Protected routes pass through the `authenticate` (+ permission) hook before the handler.
- Stripe/Telegram webhook bodies stay raw (`request.rawBody`) for signature verification.
- Never log tokens, passwords, or PII.

## Local dev & Docker networking

- Two dev modes: **full stack in Docker** —
  `docker compose -f docker/compose/docker-compose.dev.yml up` runs app + Postgres +
  Redis + Kafka + RabbitMQ; **infra-only** —
  `docker compose -f docker/compose/docker-compose.images.yml up` runs just infra
  while the app runs on the host via `pnpm dev`.
- All containers join one shared named Docker network. When the app runs **inside**
  Docker it reaches infra by the **Compose service name as host — never `localhost`**:
  `DATABASE_URL=postgresql://…@postgres:5432/<db>`, `REDIS_URL=redis://redis:6379`,
  `KAFKA_BROKERS=kafka:9092` (internal listener), `RABBITMQ_URL=amqp://rabbitmq:5672`.
- When the app runs **on the host** against infra-only Docker, use `localhost` +
  the published ports instead.
- `.env.example` documents both forms; the Compose files declare the shared network
  and attach every container.

## i18n

- All user-facing strings resolve through `shared/i18n` (`translateError` + locale
  resolution) — no hardcoded message text in responses.

## Testing

- **Where tests live (HARD):** every test file goes in `test/` (`main`, `app`, `setup`, `helpers`, `e2e/`), at the path that
  mirrors its source file — see `context/architecture.md` → **Test structure**. Never beside a
  source file, never inside a module/feature folder. `setup` keeps the suite
  self-contained: tests run on a clean checkout with no developer `.env`.
- Vitest for unit/integration; HTTP tests drive the app via `app.inject()` (no Supertest).
  New behavior ships with a happy-path test plus at least one edge/error case.
  Playwright for e2e.
- Pre-existing tests stay green; a change that breaks them is not done.

## Comments, TODOs, dependencies

- Comments explain *why*, where the code can't. No TODO/FIXME/HACK without a linked bug or feature.
- Prefer existing dependencies; a new one requires developer approval (note it in the build report).
- Before using any third-party library, load its installed skill if present or verify
  against the installed version's docs — APIs drift, training data goes stale.
- pnpm is the package manager (see `context/architecture.md`); do not introduce a second lockfile.
