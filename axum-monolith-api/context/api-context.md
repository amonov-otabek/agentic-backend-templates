# API Context — Backend Surface

Machine-readable backend contract: the envelope, auth model, shared conventions, and the
living endpoint registry. `context/api-rules.md` says how to build endpoints; this file IS
the contract they share. Keep it consistent with `context/architecture.md`.

## Response envelope (every endpoint, no exceptions)

Defined once in `shared/response.rs`; handlers return `Result<ApiResponse<T>, AppError>`.

```rust
#[derive(Serialize, ToSchema)]
#[serde(rename_all = "camelCase")]
pub struct Success<T> { pub success: bool /* true */, pub data: T, #[serde(skip_serializing_if = "Option::is_none")] pub meta: Option<PaginationMeta> }

#[derive(Serialize, ToSchema)]
pub struct Failure { pub success: bool /* false */, pub error: ErrorBody }

#[derive(Serialize, ToSchema)]
pub struct ErrorBody { pub code: ErrorCode, pub message: String, #[serde(skip_serializing_if = "Option::is_none")] pub fields: Option<HashMap<String, Vec<String>>> }

#[derive(Serialize, ToSchema)]
#[serde(rename_all = "camelCase")]
pub struct PaginationMeta { pub page: u32, pub limit: u32, pub total: u64, pub total_pages: u32 }
```

JSON on the wire is identical to every other backend template:
`{ "success": true, "data": …, "meta"?: { "page", "limit", "total", "totalPages" } }` and
`{ "success": false, "error": { "code", "message", "fields"? } }`.

## Auth model

- **JWT** access token (`JWT_ACCESS_TTL`, default 900 s) + refresh token
  (`JWT_REFRESH_TTL`, default 7 d, rotated on use). Passwords hashed with Argon2id; 2FA via
  `totp-rs`. Bearer token in `Authorization`; WebSocket upgrade uses the same JWT.
- Identity in handlers: the `AuthUser` extractor verifies the token and yields
  `{ user_id, roles }`. A `RequirePermission` check (driven by `roles` / `permissions`
  tables) runs before the service.
- Default: **protected**. A handler without `AuthUser` must be in the public list in
  `routes.rs` (health, sign-up/sign-in, verify, forgot/reset, OAuth callback, webhooks).
- Ownership: resource access checks the resource belongs to the caller (or the role
  permits) — return 404 for resources the caller must not know exist.

## Pagination convention

- Query: `?page=1&limit=20` via the `Pagination` extractor (`page` ≥ 1, default 1;
  `limit` 1–100, default 20). List endpoints add their own validated filters.
- Response: `meta: { page, limit, total, totalPages }`.

## Validation convention

- `serde` + `validator` derive on `dto.rs` structs, run by the `ValidatedJson<T>` /
  `ValidatedQuery<T>` extractors. Failure → 400 `VALIDATION_ERROR` with `error.fields`.
- Unknown JSON fields are rejected (`#[serde(deny_unknown_fields)]`) on input DTOs.

## Events / background jobs

- **Kafka** (`rdkafka`): topics grouped by aggregate in `events/topics.rs`
  (`user.events`, `payment.events`, …; catch-all `app.events`).
- **Transactional outbox**: `events::publisher::publish(&mut tx, event)` inserts into
  `domain_events` inside the caller's transaction; `shared/outbox/sweeper.rs` publishes
  to Kafka and marks rows sent.
- **Idempotency**: consumers dedupe via `processed_events` (insert-or-skip on event id).
- **Queues**: RabbitMQ (`lapin`) for background work (email/SMS delivery); cron via
  `tokio-cron-scheduler` for rollups and sweeps.

## Endpoint registry (living document)

Updated by the build with every endpoint it adds or changes; checked before adding new
ones (reuse > duplicate); audited by `/review`. One row per `/api/v1` endpoint (health
endpoints are infra and exempt). Every row also has a `#[utoipa::path]` on its handler.

| Method | Path | Auth | Feature | Purpose |
| --- | --- | --- | --- | --- |
| _(empty — first row added by the first module feature)_ |

## Invariants

1. No `/api/v1` endpoint outside the registry and the OpenAPI document.
2. No response outside the envelope.
3. Wire types are defined once (in `dto.rs` / `shared/response.rs`) and derived into
   OpenAPI with `utoipa` — never re-declared by hand.
