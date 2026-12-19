# API Context — Backend Surface

Machine-readable backend contract: the envelope, auth model, shared conventions,
and the living endpoint registry. `context/api-rules.md` says how to build endpoints;
this file IS the contract they share. Filled from the `typescript-nestjs-monolith-api`
reference — keep it consistent with `context/architecture.md`.

## Response envelope (every endpoint, no exceptions)

Defined once in `shared/types/api.types.ts`; emitted via `shared/utils/response.ts`
helpers (`successResponse` / `createdResponse` / `paginatedResponse`, plus the
service-layer `paginate`). NestJS controllers return these objects directly.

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
Errors are produced by `AppError` and serialized by the global `AppExceptionFilter`.

## Auth model

- Mechanism: **JWT** — access token (`JWT_EXPIRES_TTL`, default 900s / 15m) +
  refresh token (`JWT_REFRESH_EXPIRES_TTL`, default 604800s / 7d). Passwords hashed
  with `bcryptjs` (`shared/utils/bcrypt.ts`, SALT_ROUNDS=12); 2FA via `otplib`. Bearer
  token in `Authorization`; the WebSocket connection uses the same JWT on the handshake.
- Identity in handlers: `JwtAuthGuard` verifies the token and populates the request
  user; controllers read it via the `@CurrentUser()` decorator. `PermissionGuard`
  reads `@RequirePermissions()` metadata and enforces RBAC (driven by the
  `roles` / `permissions` tables).
- Default: **routes are protected by default** — both guards are registered globally
  via `APP_GUARD` in `app.module.ts` (allowlist model, opposite of Express). Public
  routes opt out with `@Public()`. Public: health endpoints, login/register, webhooks.
- Ownership: protected resource access checks the resource belongs to the caller
  (or the role permits) — return 404 for resources the caller must not know exist.

## Pagination convention

- Query params: `?page=1&limit=20`. The pagination schema
  (`shared/validators/pagination.ts`): `page` ≥ 1 (default 1), `limit` 1–100
  (default 20). List endpoints extend it with their own filters.
- Response: `meta: { page, limit, total, totalPages }` per the envelope.

## Validation convention

- Library: **Zod**. One schema per input surface, in the module's `validators/`
  folder; shared schemas (e.g. pagination) live in `shared/validators/`.
- Applied via `ZodValidationPipe` (`@Body(new ZodValidationPipe(Schema))`); failure →
  a `ValidationError` (422) with field errors in `error.fields` and a human-readable
  `error.message`, serialized by `AppExceptionFilter`.

## Events / background jobs

- **Kafka** via `events/event.service.ts`. Topics are grouped by aggregate in
  `events/event.topics.ts` (`user.events`, `payment.events`, with `app.events` as the
  fallback) plus an event-name → topic map.
- **Direct publish**: `eventService.publish()` calls `producer.send()` straight to Kafka
  after the DB write. A transactional outbox (`shared/outbox/*`, `domain_events` migration
  023) is scaffolded but NOT wired — there is no atomic commit-and-publish guarantee yet;
  publishing is best-effort.
- **Event names** are PascalCase, e.g. `UserSignedUp`, `UserLoggedIn`, `UserLoggedOut`,
  `PasswordChanged`, `RoleAssigned`, `PaymentConfirmed`, `PaymentRefunded` (full map in
  `events/event.topics.ts`). There are no dotted-lowercase event names.
- **Idempotency**: consumers dedupe via a `processed_events` table.
- **Queues**: RabbitMQ via `queues/queue.service.ts` + `queue.names.ts` for background
  work (email/SMS delivery). Scheduling via the custom `shared/providers/cron.provider`
  (croner); `@nestjs/schedule` `ScheduleModule.forRoot()` is imported but the rollup cron
  is not wired at boot.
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
