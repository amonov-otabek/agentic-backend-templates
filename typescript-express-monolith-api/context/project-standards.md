# Project Standards

Implementation rules for all code. Derived from the `typescript-express-monolith-api`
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

- **Controllers** thin: parse request → validate (Zod) → call a service → send via a
  response helper. No business logic, no SQL.
- **Services** hold business logic, exported as functions. They orchestrate
  repositories, providers, and transactions.
- **Repositories** own all SQL — raw parameterized `pool.query(text, params)`. No SQL
  anywhere else. Never interpolate values into SQL strings.
- **Models** are plain TS interfaces for row shapes — no behavior.
- **Validators** are Zod schemas, one per input surface.

## Responses & errors

- Every response uses the shared envelope (`shared/utils/response.ts`):
  `sendSuccess` / `sendCreated` / `sendNoContent` / `sendPaginated` / `sendError`.
- Errors flow through `AppError` (`shared/errors/app.error.ts`) and the central
  `error.middleware`. Never send ad-hoc error shapes.
- Never leak internals (stack traces, SQL, secrets) in responses; log full context
  server-side via `pino` (prefix the log with the operation).
- No empty catch blocks; expected failures (validation, not-found, conflict) are flow.

## Async wiring

- Route handlers that await go through `asyncHandler` so rejections reach the error middleware.
- Multi-write operations run inside `withTransaction` (`shared/utils/transaction.ts`).
- Emit domain events via the outbox (publisher writes in the caller's transaction) —
  never publish to Kafka directly from a service mid-transaction.

## Database

- Migrations are numbered (`NNN_description.sql`), forward-only, idempotent, and
  tracked in the `migrations` table. Schema changes go through migrations only.
- `uuid_generate_v4()` PKs; `TIMESTAMPTZ` for all timestamps; `created_at`/`updated_at`
  on every table; soft delete via `deleted_at` where applicable.

## Local dev & Docker networking

- Two dev modes: **full stack in Docker** (`docker/compose/docker-compose.dev.yml` —
  app + Postgres + Redis + Kafka + RabbitMQ) and **infra-only**
  (`docker/compose/docker-compose.images.yml` — infra only, app runs on the host via
  `pnpm dev`).
- All containers join **one shared named Docker network**. When the app runs **inside**
  Docker, reach infra by **Compose service name as the host — never `localhost`** (which
  inside a container resolves to the container itself): `postgres:5432`, `redis:6379`,
  `kafka:9092` (internal listener), `rabbitmq:5672`. When the app runs **on the host**
  against infra-only Docker, use `localhost` + the published ports.
- `.env.example` documents **both** forms (service-name hosts for the in-Docker stack;
  `localhost` for host-run); the Compose file declares the shared network and attaches
  every container to it.

## Security

- Secrets only via env (validated by Zod at boot); secrets ≥ 32 chars. Never hardcode.
- `bcryptjs` for password hashing; JWT for access/refresh; `otplib` for 2FA.
- Security middleware (helmet, cors, rate-limit) applied in `buildApp`. Protected
  routes pass through `auth` + `permission` middleware before the controller.
- Stripe/Telegram webhook bodies stay raw for signature verification.
- Never log tokens, passwords, or PII.

## i18n

- All user-facing strings resolve through `shared/i18n` — no hardcoded message text in
  responses.

## Testing

- **Where tests live (HARD):** every test file goes in `test/` (`main`, `app`, `setup`, `helpers`, `e2e/`), at the path that
  mirrors its source file — see `context/architecture.md` → **Test structure**. Never beside a
  source file, never inside a module/feature folder. `setup` keeps the suite
  self-contained: tests run on a clean checkout with no developer `.env`.
- Vitest for unit/integration; new behavior ships with a happy-path test plus at least
  one edge/error case. Supertest for HTTP, Playwright for e2e.
- Pre-existing tests stay green; a change that breaks them is not done.

## Comments, TODOs, dependencies

- Comments explain *why*, where the code can't. No TODO/FIXME/HACK without a linked bug or feature.
- Prefer existing dependencies; a new one requires developer approval (note it in the build report).
- Before using any third-party library, load its installed skill if present or verify
  against the installed version's docs — APIs drift, training data goes stale.
- pnpm is the package manager (see `context/architecture.md`); do not introduce a second lockfile.
