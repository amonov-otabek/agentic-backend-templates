# API Context — Backend Surface

Machine-readable backend contract: the envelope, auth model, shared conventions,
and the living endpoint registry. `context/api-rules.md` says how to build endpoints;
this file IS the contract they share. Canonical FastAPI sibling to the
`typescript-express-monolith-api` reference — keep it consistent with `context/architecture.md`.

## Response envelope (every endpoint, no exceptions)

Defined once in `shared/schemas/api.py` (Pydantic v2 generics); emitted via
`shared/utils/response.py` helpers (`success` / `created` / `no_content` /
`paginated` / `error`). Routers declare these as their `response_model`.

```python
# success
class SuccessResponse(BaseModel, Generic[T]):
    success: Literal[True] = True
    data: T
    meta: PaginationMeta | None = None      # present on paginated lists

# error
class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: dict[str, list[str]] | None = None

class ErrorResponse(BaseModel):
    success: Literal[False] = False
    error: ErrorDetail

class PaginationMeta(BaseModel):
    page: int
    limit: int
    total: int
    total_pages: int
```

Note the error is an **object** (`{ code, message, fields? }`), not a bare string.

## Auth model

- Mechanism: **JWT** — access token (`JWT_ACCESS_TTL`, default 900s / 15m) +
  refresh token (`JWT_REFRESH_TTL`, default 604800s / 7d). Passwords hashed
  with `passlib[bcrypt]`; 2FA via `pyotp`. Bearer token in `Authorization`; WebSocket
  endpoints use the same JWT on the handshake (query param or subprotocol).
- Identity in handlers: a `get_current_user` dependency verifies the token and returns
  the authenticated user; a `require_permission(...)` dependency enforces
  roles/permissions (driven by the `roles` / `permissions` tables).
- Default: **routes are public unless they declare the `auth` dependency** (FastAPI
  convention — opposite of an allowlist). Protected routes add `Depends(get_current_user)`
  (+ permission) before the handler. Public: health endpoints, login/register, webhooks.
- Ownership: protected resource access checks the resource belongs to the caller
  (or the role permits) — return 404 for resources the caller must not know exist.

## Pagination convention

- Query params: `?page=1&limit=20`. A `PaginationParams` dependency
  (`shared/schemas/pagination.py`): `page` ≥ 1 (default 1), `limit` 1–100
  (default 20). List endpoints extend it with their own filters.
- Response: `meta: { page, limit, total, total_pages }` per the envelope.

## Validation convention

- Library: **Pydantic v2**. One model per input surface, in the module's `schemas/`
  folder; shared models (e.g. pagination) live in `shared/schemas/`.
- FastAPI validates request bodies/params against the models automatically; failures
  are remapped by an exception handler → 400 with field errors in `error.fields` and a
  human-readable `error.message` (envelope shape, not FastAPI's default 422 body).

## Events / background jobs

- **Kafka** via `events/event_service.py` (aiokafka producer/consumer). Topics are
  grouped by aggregate in `events/event_topics.py` (`user.events`, `payment.events`, …)
  with an event-name → topic map (`resolve_topic_for_event`, catch-all `app.events`).
- **Transactional outbox**: publishers write domain events into `domain_events` in the
  caller's transaction; `shared/outbox/outbox_sweeper.py` polls and publishes to Kafka —
  events commit atomically with state changes.
- **Idempotency**: consumers dedupe via the `processed_events` table.
- **Queues**: RabbitMQ (`aio-pika`) / Celery via `queues/queue_service.py` +
  `queue_names.py` for background work (email delivery, etc.).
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
3. Schemas shared between layers are defined once in `shared/schemas` (or the module's
   `schemas/`) and imported — never duplicated by hand.
