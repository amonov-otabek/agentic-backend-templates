# Project Standards

Implementation rules for all code. Derived from the `typescript-express-monolith-api`
reference, adapted for a **microservices** topology. Backend-only project — UI rules
do not apply. Treat as locked.

## Engineering mindset

1. **Think first** — read the feature file and relevant context before writing code.
2. **Scope is sacred** — build what the capability says; nothing more, nothing less.
3. **Every change is verifiable** — if it can't be tested or observed, it isn't done.
4. **Clean over clever** — boring, readable code wins.
5. **One thing at a time** — never mix refactoring with feature work.
6. **Failures are expected** — handle errors as first-class flow; assume the network,
   Kafka, and peer services can be down.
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

## Service boundaries (HARD)

- A service owns one domain and **one Postgres database**. It connects only to its own DB.
- **No cross-service code imports.** The only shared code is `packages/shared-contracts`.
  Never reach into another service's `modules/`, `repositories/`, or `models/`.
- **No cross-service DB access.** No shared tables, no cross-service foreign keys, no joins
  across boundaries. Non-identity services hold `user_id` and other reference IDs as bare
  values and resolve detail (when truly needed) via events or DTOs in shared-contracts.
- **Gateway is the only public surface.** Service routers do **not** add `/api/v1` — the
  gateway owns that prefix and routes by path. Services mount their module routers bare.

## TypeScript

- Strict mode (`strict: true`), `noUnusedLocals`, `noUnusedParameters`,
  `noImplicitReturns`, `noFallthroughCasesInSwitch` all on.
- No `any` — use precise types or `unknown` + narrowing. No `as` to silence errors.
- `module: Node16` / ES2022. Use each package's path aliases (`@configs/*`, `@modules/*`,
  `@shared/*`, `@events/*`, `@database/*`) — not deep relative `../../..` chains.
- Import shared types/contracts from `@app/shared-contracts`, never by hand-copying them.
- Explicit return types on exported functions.
- Validate all external input (body, params, query, **and inbound event payloads**) with Zod.

## Layered module rules

- **Controllers** thin: parse request → validate (Zod) → call a service → send via a
  response helper. No business logic, no SQL.
- **Services** hold business logic, exported as functions. They orchestrate repositories,
  providers, transactions, and event publishing.
- **Repositories** own all SQL — raw parameterized `pool.query(text, params)` against
  **this service's** pool. No SQL anywhere else. Never interpolate values into SQL strings.
- **Models** are plain TS interfaces for row shapes — no behavior.
- **Validators** are Zod schemas, one per input surface.
- **Subscribers** validate inbound event payloads against the shared-contracts schema
  before acting; dedupe via `processed_events`.

## Events-first & the outbox

- Cross-domain reactions go through **Kafka domain events**, not synchronous calls.
- Emit events via the **per-service outbox**: the publisher writes the event into this
  service's `domain_events` inside the caller's transaction, so the event commits
  atomically with the state change. Never publish to Kafka directly from a service
  mid-transaction.
- Event **names are PascalCase** (`UserSignedUp`, `PaymentConfirmed`); the name → topic map
  lives in each publishing service's `events/event.topics.ts`, and the **payload schema
  lives in `packages/shared-contracts/events/`** (the contract both sides import).
- Consumers are **idempotent** (dedupe via `processed_events`) and use a **distinct Kafka
  consumer `groupId` per subscriber**. Subscribers create their topic (idempotent) before subscribing.
- Synchronous service-to-service calls are allowed only where unavoidable, only through the
  gateway or a direct call wrapped in a **circuit breaker + timeout**, and need developer sign-off.

## Gateway & auth

- Identity mints JWT access+refresh; the **gateway verifies once** (shared secret or JWKS)
  and injects trusted `x-user-id` / `x-roles`. Services read identity from those headers
  (via the identity-header middleware), not by re-verifying the raw JWT.
- Services **re-check critical permissions** server-side — never trust the client, and treat
  headers as authoritative only because they come from the gateway on a private network.
- The gateway applies cors, helmet, rate-limit, request-id/trace-id, and passes error
  envelopes through unchanged.

## Inter-service communication (pick the lightest mechanism)

- **Kafka domain events** (via the outbox) for "something happened" that others may react to.
- **RabbitMQ job queues** for "do this background work" that one worker handles.
- **HTTP/REST through the gateway** for all client (north-south) traffic.
- **Synchronous east-west calls default to HTTP/REST** — and only when an immediate answer is
  truly required. Wrap every sync call in a **circuit breaker + timeout**; it needs developer sign-off.
- **gRPC is NOT used in the current template.** Treat it as a future option the **project owner
  may add later** for hot, high-frequency, latency-sensitive internal calls. Do not introduce
  gRPC until the owner opts in — keep sync calls REST.
- **Avoid sync reads — keep a local read-model instead.** Cache the few fields you need from
  another service's events into your own DB (e.g. minimal user fields from `UserSignedUp`),
  so you never call another service at request time just to read its data.

## Responses & errors

- Every response uses the shared envelope from `@app/shared-contracts`; emit via the
  service's `shared/utils/response.ts` helpers (`sendSuccess` / `sendCreated` /
  `sendNoContent` / `sendPaginated` / `sendError`).
- Errors flow through `AppError` (built on the shared-contracts `ErrorCode`) and the central
  error middleware. Never send ad-hoc error shapes. The gateway does not re-wrap them.
- Never leak internals (stack traces, SQL, secrets, upstream URLs) in responses; log full
  context server-side via `pino`, bound to the trace-id.
- No empty catch blocks; expected failures (validation, not-found, conflict) are flow.

## Async wiring

- Route handlers that await go through `asyncHandler` so rejections reach the error middleware.
- Multi-write operations run inside `withTransaction` (`shared/utils/transaction.ts`); the
  outbox insert participates in that transaction.

## Database

- **Per-service migrations** are numbered (`NNN_description.sql`), forward-only, idempotent,
  and tracked in that DB's `migrations` table. A migration touches **only its own service's
  tables**. Schema changes go through migrations only.
- `uuid_generate_v4()` PKs; `TIMESTAMPTZ` for all timestamps; `created_at`/`updated_at` on
  every table; soft delete via `deleted_at` where applicable.
- Every service includes the standard `domain_events` (outbox) and `processed_events`
  (idempotency) tables in its own migrations.

## Local dev & Docker networking

- Run the whole stack with `docker compose` (gateway + 6 services + postgres + redis + kafka +
  rabbitmq). All containers join **one shared Compose network**.
- **Connect by Compose service name, never `localhost`.** Inside Docker, `localhost` is the
  container itself — to reach infra or another service use its service name as the host:
  `postgres:5432`, `redis:6379`, `kafka:9092` (internal listener), `rabbitmq:5672`, and
  `http://identity-service:3001` (etc.). Env vars (`DATABASE_URL`, `REDIS_URL`, `KAFKA_BROKERS`,
  `RABBITMQ_URL`, and the per-service base URLs) must use service names when running in Docker.
- `.env.example` documents both forms: service-name hosts for Docker, `localhost` only for
  running a single service bare on the host machine (outside Docker).
- The Compose file defines the named network and attaches every container to it; new services
  must be added to that network and addressed by name.

## Security

- Secrets only via env (validated by Zod at boot); secrets ≥ 32 chars. Never hardcode.
- The JWT verification secret/JWKS is shared between identity and the gateway only.
- `bcryptjs` for password hashing; JWT for access/refresh; `otplib` for 2FA (identity-service).
- Stripe/Telegram webhook bodies stay raw for signature verification.
- Never log tokens, passwords, PII, or internal upstream URLs.

## i18n

- All user-facing strings resolve through `shared/i18n` using keys defined in
  `@app/shared-contracts` — no hardcoded message text in responses.

## Testing

- **Where tests live (HARD):** every test file goes in `test/` (`main`, `app`, `setup`, `helpers`, `e2e/`), at the path that
  mirrors its source file — see `context/architecture.md` → **Test structure**. Never beside a
  source file, never inside a module/feature folder. `setup` keeps the suite
  self-contained: tests run on a clean checkout with no developer `.env`.
- Vitest for unit/integration; new behavior ships with a happy-path test plus at least one
  edge/error case. Supertest for HTTP.
- **Contract tests** are mandatory where services share a boundary: a publisher's emitted
  event and a consumer's expected payload must both validate against the shared-contracts
  schema, and cross-service DTOs are asserted against their shared-contracts type.
- Test one service in isolation (its own DB + mocked peers/events); do not spin up the whole
  fleet for a unit test.
- Pre-existing tests stay green across **all** workspace packages; a change that breaks them is not done.

## Comments, TODOs, dependencies

- Comments explain *why*, where the code can't. No TODO/FIXME/HACK without a linked bug or feature.
- Prefer existing dependencies; a new one requires developer approval (note it in the build report).
  Integration deps (stripe, twilio, etc.) live **only in the service that needs them**, not
  at the root.
- Before using any third-party library, load its installed skill if present or verify against
  the installed version's docs — APIs drift, training data goes stale.
- pnpm workspace is the package manager (see `context/architecture.md`); one root lockfile only.
