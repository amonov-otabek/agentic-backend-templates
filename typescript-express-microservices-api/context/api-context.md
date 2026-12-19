# API Context — Backend Surface

Machine-readable backend contract: the envelope, the gateway routing + central-auth
model, shared conventions, the Kafka event catalog, and the living endpoint registry.
`context/api-rules.md` says how to build endpoints; this file IS the contract they share.
Re-shaped from `typescript-express-monolith-api` for a **microservices** topology — keep it consistent
with `context/architecture.md`. Inter-service contracts (envelope, error codes, event
payloads, DTOs) are owned by **`packages/shared-contracts`**, not duplicated here.

## Response envelope (every endpoint, no exceptions)

Defined once in `packages/shared-contracts` (`envelope.ts`); emitted via each service's
`shared/utils/response.ts` helpers (`sendSuccess` / `sendCreated` / `sendNoContent` /
`sendPaginated` / `sendError`). The gateway forwards both shapes through **unchanged**.

```ts
// success
interface SuccessResponse<T> {
  success: true;
  data: T;
  meta?: PaginationMeta;          // present on paginated lists
}

// error
interface ErrorResponse {
  success: false;
  error: { code: string; message: string; fields?: Record<string, string[]> };
}

interface PaginationMeta { page: number; limit: number; total: number; totalPages: number }
```

Note the error is an **object** (`{ code, message, fields? }`), not a bare string.
`code` is an `ErrorCode` from shared-contracts; `message` is i18n-resolved by the service.

## Gateway routing model

- **Single public surface**: clients only call the gateway at `/api/v1/*`. Services are
  not exposed publicly.
- **Path-prefix routing**: the gateway maps a path prefix to the owning service's upstream
  URL via a static registry (`gateway/src/configs/service-registry.ts`) and proxies with
  `http-proxy-middleware`. Indicative map:

  | Prefix (`/api/v1/...`) | Upstream service |
  | --- | --- |
  | `/auth`, `/profile`, `/sessions`, `/devices`, `/2fa`, `/oauth`, `/security`, `/admin`, `/password` | identity-service |
  | `/messages` | message-service |
  | `/notifications` | notification-service |
  | `/payments`, `/invoices` | payment-service |
  | `/audit` | audit-service |
  | `/analytics` | analytic-service |

- **Error & envelope passthrough**: upstream error envelopes are returned verbatim; the
  gateway only synthesizes an envelope when the upstream is unreachable (502/503) or auth
  fails at the gateway itself (401/403).

## Central auth + identity-header injection

- **Mechanism**: **JWT** — access token (`JWT_EXPIRES_TTL`, default 900s / 15m) + refresh
  token (`JWT_REFRESH_EXPIRES_TTL`, default 604800s / 7d), minted by **identity-service**.
  Passwords hashed with `bcryptjs`; 2FA via `otplib`. Bearer token in `Authorization`.
- **Verified at the gateway**: the gateway verifies the JWT once (shared secret / JWKS),
  then **injects trusted identity headers** into the upstream request:
  - `x-user-id` — authenticated user id
  - `x-roles` — comma-separated roles
  - `x-request-id` / `x-trace-id` — propagated for tracing
- **In services**: an identity-header middleware reads `x-user-id` / `x-roles` into
  `req.user` (typed via `shared/types/express.d.ts`). Services do **not** re-verify the raw
  JWT; they **re-check critical permissions** against the forwarded roles.
- **Public vs protected**: routes are public unless the gateway marks the prefix as
  protected (auth enforced before proxying). Public: health endpoints, login/register,
  webhooks. Services additionally strip any client-supplied `x-user-id`/`x-roles` so only
  the gateway can set them.
- **Ownership**: protected resource access checks the resource belongs to the caller (or the
  role permits) — return 404 for resources the caller must not know exist.

## Pagination convention

- Query params: `?page=1&limit=20`. Shared `PaginationQuerySchema`: `page` ≥ 1 (default 1),
  `limit` 1–100 (default 20). List endpoints extend it with their own filters.
- Response: `meta: { page, limit, total, totalPages }` per the envelope.

## Validation convention

- Library: **Zod**. One schema per input surface, in the module's `validators/` folder;
  shared schemas (pagination) and all cross-service payload schemas live in shared-contracts.
- Validated through `shared/utils/validator.ts`; failure → 400 with field errors in
  `error.fields` and a human-readable `error.message`.
- **Inbound event payloads** are validated against their shared-contracts schema in the
  subscriber before any side effect.

## Communication transports (summary)

- **Async events** → Kafka (via the per-service outbox) — primary cross-service mechanism (below).
- **Async jobs** → RabbitMQ work queues (`email.jobs`/`sms.jobs`/`telegram.jobs`) — one worker per job.
- **Sync (north-south)** → HTTP/REST through the gateway (the public `/api/v1/*` surface).
- **Sync (east-west)** → **HTTP/REST by default** (circuit breaker + timeout), used sparingly;
  prefer a local read-model fed by events over a sync read. **gRPC is not used in this template** —
  it is reserved as a future option the project owner may add for hot internal paths.

## Events — inter-service contract

- **Transport**: Kafka via each service's `events/event.service.ts`. Topics are grouped by
  aggregate in `events/event.topics.ts` (`user.events`, `payment.events`, …) with an
  event-name → topic map (`resolveTopicForEvent`, catch-all `app.events`).
- **Per-service transactional outbox**: publishers write domain events into **this
  service's** `domain_events` in the caller's transaction; `shared/outbox/outbox.sweeper.ts`
  polls and publishes to Kafka — events commit atomically with state changes.
- **Idempotency**: consumers dedupe via **this service's** `processed_events` table, each
  subscriber using a distinct consumer `groupId`.
- **Payload schemas**: defined once in `packages/shared-contracts/events/` (PascalCase
  event name → Zod schema + type); publisher and consumer both import them.

### Event catalog (PascalCase; publisher → consumers)

| Event | Topic | Publisher | Consumers | Purpose |
| --- | --- | --- | --- | --- |
| `UserSignedUp` | `user.events` | identity | message (welcome email), analytic (signup metric), notification (welcome) | new account created |
| `UserLoggedIn` | `user.events` | identity | audit, analytic | successful login |
| `UserLoggedOut` | `user.events` | identity | audit | logout |
| `LoginRateLimited` | `user.events` | identity | audit (security alert) | too many login attempts |
| `PasswordChanged` | `user.events` | identity | message (notice email), audit | password updated |
| `RoleAssigned` | `user.events` | identity | audit | role granted |
| `RolePromoted` | `user.events` | identity | audit | role elevated |
| `RoleRevoked` | `user.events` | identity | audit | role removed |
| `StaffAccountCreated` | `user.events` | identity | message (invite), audit | staff account provisioned |
| `InitialPasswordSet` | `user.events` | identity | audit | first password set |
| `AccountClosureRequested` | `user.events` | identity | message, audit | closure scheduled |
| `AccountClosureCancelled` | `user.events` | identity | audit | closure cancelled |
| `AccountDeleted` | `user.events` | identity | message, notification, payment, audit, analytic (purge `user_id` refs) | account deleted (GDPR) |
| `PaymentConfirmed` | `payment.events` | payment | notification, message (receipt), analytic, audit | payment succeeded |
| `PaymentRefunded` | `payment.events` | payment | notification, message, analytic, audit | payment refunded |

Consumer columns are the locked default reactions; a service adds a subscriber only for
events it actually reacts to. New events are added to shared-contracts + the publishing
service's topic map first, then consumed.

## Endpoint registry (living document)

Updated by the build with every endpoint they add or change; checked before adding new ones
(reuse > duplicate); audited by /review. One row per **public** `/api/v1` endpoint (the
gateway path). The "Service" column names the upstream that handles it. (Ops/health
endpoints — `/health`, `/health/live`, `/health/ready`, the gateway aggregate — are infra,
not API endpoints, and are exempt from the registry.)

| Method | Path | Service | Auth | Feature | Purpose |
| --- | --- | --- | --- | --- | --- |
| _(empty — first row added by the first service feature)_ |

## Invariants

1. No public endpoint outside the gateway `/api/v1` surface, and none outside this registry.
2. No response outside the envelope (success object / error object); the gateway never re-wraps.
3. Cross-service contracts (envelope, `ErrorCode`, event payloads, DTOs) are defined once in
   `packages/shared-contracts` and imported — never duplicated by hand in a service.
4. Cross-domain reactions go through the event catalog above, not direct service-to-service calls.
