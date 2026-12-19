# API Context — Backend Surface

Machine-readable backend contract: the envelope, auth model, shared conventions,
and the living endpoint registry. `context/api-rules.md` says how to build endpoints;
this file IS the contract they share. Filled from the `typescript-express-monolith-api`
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
  with `bcryptjs`; 2FA via `otplib`. Bearer token in `Authorization`; Socket.IO uses
  the same JWT on the handshake.
- Identity in handlers: the `auth` middleware verifies the token and populates
  `req.user` (typed via `shared/types/express.d.ts`). The `permission` middleware
  enforces roles/permissions (driven by the `roles` / `permissions` tables).
- Default: **routes are public unless they apply the `auth` middleware** (Express
  convention — opposite of an allowlist). Protected routes explicitly chain
  `auth` (+ `permission`) before the controller. Public: health endpoints,
  login/register, webhooks.
- Ownership: protected resource access checks the resource belongs to the caller
  (or the role permits) — return 404 for resources the caller must not know exist.

## Pagination convention

- Query params: `?page=1&limit=20`. `PaginationQuerySchema`
  (`shared/validators/pagination.ts`): `page` ≥ 1 (default 1), `limit` 1–100
  (default 20). List endpoints extend it with their own filters.
- Response: `meta: { page, limit, total, totalPages }` per the envelope.

## Validation convention

- Library: **Zod**. One schema per input surface, in the module's `validators/`
  folder; shared schemas (e.g. pagination) live in `shared/validators/`.
- Validated through `shared/utils/validator.ts`; failure → 400 with field errors in
  `error.fields` and a human-readable `error.message`.

## Events / background jobs

- **Kafka** via `events/event.service.ts`. Topics are grouped by aggregate in
  `events/event.topics.ts` (`user.events`, `payment.events`, …) with an
  event-name → topic map (`resolveTopicForEvent`, catch-all `app.events`).
- **Transactional outbox**: publishers write domain events into `domain_events` in
  the caller's transaction; `shared/outbox/outbox.sweeper.ts` polls and publishes to
  Kafka — events commit atomically with state changes.
- **Idempotency**: consumers dedupe via the `processed_events` table.
- **Queues**: RabbitMQ / BullMQ via `queues/queue.service.ts` + `queue.names.ts` for
  background work (email delivery, etc.).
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
