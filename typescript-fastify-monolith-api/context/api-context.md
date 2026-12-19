# API Context — Backend Surface

Machine-readable backend contract: the envelope, auth model, shared conventions,
and the living endpoint registry. `context/api-rules.md` says how to build endpoints;
this file IS the contract they share. Filled from the `typescript-fastify-monolith-api`
reference — keep it consistent with `context/architecture.md`.

## Response envelope (every endpoint, no exceptions)

Defined once in `shared/types/api.types.ts`; emitted via `shared/utils/response.ts`
helpers (`sendSuccess` / `sendCreated` / `sendNoContent` / `sendPaginated` / `sendError`).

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

## Auth model

- Mechanism: **JWT** — access token (`JWT_EXPIRES_TTL`, default 900s / 15m) +
  refresh token (`JWT_REFRESH_EXPIRES_TTL`, default 604800s / 7d). Passwords hashed
  with `bcryptjs`; 2FA via `otplib`. Bearer token in `Authorization`; the `/ws`
  upgrade uses the same JWT on the handshake.
- Identity in handlers: the `authenticate` hook (`shared/hooks/auth.hook.ts`) verifies
  the token and populates `request.user` (typed via `shared/types/fastify.d.ts`). The
  permission hook enforces roles/permissions (driven by the `roles` / `permissions` tables).
- Default: **routes are public unless a route plugin applies the `authenticate` hook**
  (Fastify convention — opposite of an allowlist). Protected route plugins add
  `app.addHook('preHandler', authenticate)` (+ permission) before their handlers.
  Public: health endpoints, login/register, webhooks.
- Ownership: protected resource access checks the resource belongs to the caller
  (or the role permits) — return 404 for resources the caller must not know exist.

## Pagination convention

- Query params: `?page=1&limit=20`. `PaginationQuerySchema`
  (`shared/validators/pagination.ts`): `page` ≥ 1 (default 1), `limit` 1–100
  (default 20). List endpoints extend it with their own filters.
- Response: `meta: { page, limit, total, totalPages }` per the envelope. Services
  return `Paginated<T>` (`paginate(...)` helper); handlers pass it to `sendPaginated`.

## Validation convention

- Library: **Zod**. One schema per input surface, in the module's `validators/`
  folder; shared schemas (e.g. pagination) live in `shared/validators/`.
- Validated through `shared/utils/validator.ts` (`validate(Schema, request.body)`);
  failure → 400 with field errors in `error.fields` and a human-readable `error.message`.
- Every route also declares a Fastify `schema` block (tags/summary/security) for Swagger;
  Zod remains the source of truth for runtime validation.

## Events / background jobs

- **Kafka** via `events/event.service.ts`. Topics are grouped by aggregate in
  `events/event.topics.ts` (only two topics exist: `user.events` and `payment.events`)
  with an event-name → topic map (`resolveTopicForEvent`, catch-all `app.events`).
- **Event names are PascalCase** (NOT dotted-lowercase). The real names emitted by the
  publishers (`events/publishers/{user,payment}.publisher.ts`):
  - User: `UserSignedUp`, `UserLoggedIn`, `UserLoggedOut`, `LoginRateLimited`,
    `PasswordChanged`, `RoleAssigned`, `RolePromoted`, `RoleRevoked`,
    `StaffAccountCreated`, `InitialPasswordSet`, `AccountClosureRequested`,
    `AccountClosureCancelled`, `AccountDeleted`.
  - Payment: `PaymentConfirmed`, `PaymentRefunded`. (There is no `PaymentSucceeded`
    or `PaymentFailed`.)
- **Outbox is partial**: `UserSignedUp`, `PaymentConfirmed`, and `PaymentRefunded` are
  written into `domain_events` inside the caller's tx (those publisher methods take a
  `PoolClient`), and `shared/outbox/outbox.sweeper.ts` (started in `server.ts`) polls
  and publishes them to Kafka. All OTHER user events publish directly via
  `eventService.publish(...)`, bypassing the outbox — so commit-atomicity only holds
  for the three outbox-routed events.
- **Idempotency**: Kafka consumers dedupe via the `processed_events` table
  (`markEventProcessed`). Synchronous in-process audit writes do NOT use it.
- **Queues**: the only async worker is the RabbitMQ email/SMS worker
  (`queues/queue.service.ts` + `queue.names.ts`, consumed by the message module).
  `bullmq` is a dependency but no BullMQ/Redis job queue is wired up.
- Domain event names, publishers, and subscribers are added by their owning module.

## Endpoint registry (living document)

Updated by the build with every endpoint they add or change; checked before adding
new ones (reuse > duplicate); audited by /review. One row per `/api/v1` endpoint.
(Ops/health endpoints — `/health`, `/health/live`, `/health/ready` — are infra, not
API endpoints, and are exempt from the registry.)

| Method | Path | Auth | Feature | Purpose |
| --- | --- | --- | --- | --- |
| _(empty — first row added by the first module feature)_ |

## Invariants

1. No `/api/v1` endpoint outside the registry.
2. No response outside the envelope (success object / error object).
3. Types shared between layers are defined once in `shared/types` and imported —
   never duplicated by hand.
