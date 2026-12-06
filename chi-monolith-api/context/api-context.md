# API Context — Backend Surface

Machine-readable backend contract: the envelope, auth model, shared conventions, and the
living endpoint registry. `context/api-rules.md` says how to build endpoints; this file IS
the contract they share. Keep it consistent with `context/architecture.md`.

## Response envelope (every endpoint, no exceptions)

Defined once in `internal/shared/response`; handlers write it with `response.JSON` / `response.Error`.

```go
type Success[T any] struct {
    Success bool            `json:"success"` // true
    Data    T               `json:"data"`
    Meta    *PaginationMeta `json:"meta,omitempty"`
}

type Failure struct {
    Success bool      `json:"success"` // false
    Error   ErrorBody `json:"error"`
}

type ErrorBody struct {
    Code    apperr.Code         `json:"code"`
    Message string              `json:"message"`
    Fields  map[string][]string `json:"fields,omitempty"`
}

type PaginationMeta struct {
    Page       int   `json:"page"`
    Limit      int   `json:"limit"`
    Total      int64 `json:"total"`
    TotalPages int   `json:"totalPages"`
}
```

JSON on the wire is identical to every other backend template:
`{ "success": true, "data": …, "meta"?: { "page", "limit", "total", "totalPages" } }` and
`{ "success": false, "error": { "code", "message", "fields"? } }`.

## Auth model

- **JWT** access token (`JWT_ACCESS_TTL`, default 900 s) + refresh token
  (`JWT_REFRESH_TTL`, default 7 d, rotated on use). Passwords hashed with Argon2id; 2FA via
  `pquerna/otp`. Bearer token in `Authorization`; WebSocket upgrade uses the same JWT.
- Identity in handlers: the `auth.Required` middleware verifies the token and puts
  `auth.User{ID, Roles}` in the request context (`auth.FromContext(ctx)`).
  `auth.RequirePermission("…")` (driven by `roles` / `permissions` tables) runs before the handler.
- Default: **protected** — `auth.Required` wraps the `/api/v1` group. Public routes are
  mounted outside it in `internal/routes` (health, sign-up/sign-in, verify, forgot/reset, OAuth callback, webhooks).
- Ownership: resource access checks the resource belongs to the caller (or the role
  permits) — return 404 for resources the caller must not know exist.

## Pagination convention

- Query: `?page=1&limit=20` via `validate.Pagination(r)` (`page` ≥ 1, default 1;
  `limit` 1–100, default 20). List endpoints add their own validated filters.
- Response: `meta: { page, limit, total, totalPages }`.

## Validation convention

- `validate` struct tags on `dto.go` structs, applied by `validate.Decode(r, &dst)`.
  Failure → 400 `VALIDATION_ERROR` with `error.fields` (keyed by the `json` name).
- Unknown JSON fields are rejected (`json.Decoder.DisallowUnknownFields`); body size is limited.

## Events / background jobs

- **Kafka** (`franz-go`): topics grouped by aggregate in `internal/events/topics.go`
  (`user.events`, `payment.events`, …; catch-all `app.events`).
- **Transactional outbox**: `events.Publish(ctx, q, event)` inserts into
  `domain_events` inside the caller's transaction; `internal/shared/outbox` sweeper publishes
  to Kafka and marks rows sent.
- **Idempotency**: consumers dedupe via `processed_events` (insert-or-skip on event id).
- **Queues**: RabbitMQ (`amqp091-go`) for background work (email/SMS delivery); cron via
  `robfig/cron/v3` for rollups and sweeps.

## Endpoint registry (living document)

Updated by the build with every endpoint it adds or changes; checked before adding new
ones (reuse > duplicate); audited by `/review`. One row per `/api/v1` endpoint (health
endpoints are infra and exempt). Every row also has a `swag` annotation on its handler.

| Method | Path | Auth | Feature | Purpose |
| --- | --- | --- | --- | --- |
| _(empty — first row added by the first module feature)_ |

## Invariants

1. No `/api/v1` endpoint outside the registry and the OpenAPI document.
2. No response outside the envelope.
3. Wire types are defined once (in `dto.go` / `internal/shared/response`) and documented
   through `swag` — never re-declared by hand.
