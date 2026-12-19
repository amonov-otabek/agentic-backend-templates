# API Context — Backend Surface

Machine-readable backend contract: the envelope, auth model, shared conventions,
and the living endpoint registry. `context/api-rules.md` says how to build endpoints;
this file IS the contract they share. Describes the planned `backends/django-python`
surface — keep it consistent with `context/architecture.md`.

## Response envelope (every endpoint, no exceptions)

Produced once by `EnvelopeJSONRenderer` (success) and `custom_exception_handler`
(error) in `apps/core/`; views return plain data/serializer output via the
`apps/core/responses.py` helpers and the renderer wraps it.

```py
# success
{
    "success": True,
    "data": ...,              # serializer output
    "meta": {...},            # present on paginated lists only
}

# error
{
    "success": False,
    "error": {
        "code": "SOME_CODE",          # stable, i18n key — assert on this
        "message": "human readable",  # localized
        "fields": {"email": ["..."]}, # optional, per-field validation errors
    },
}

# pagination meta
{"page": 1, "limit": 20, "total": 137, "totalPages": 7}
```

Note the error is an **object** (`{ code, message, fields? }`), not a bare string.

## Auth model

- Mechanism: **JWT via `djangorestframework-simplejwt`** — access token
  (`ACCESS_TOKEN_LIFETIME`, default 15m) + refresh token (`REFRESH_TOKEN_LIFETIME`,
  default 7d). Passwords hashed with Argon2/bcrypt; 2FA via `pyotp`. Bearer token in
  the `Authorization` header.
- Identity in views: `JWTAuthentication` populates `request.user`. Role/permission
  checks run via custom DRF permission classes in `apps/core/permissions.py` (driven by
  the `roles` / `permissions` models).
- Default: **default-deny** — the project sets `DEFAULT_PERMISSION_CLASSES =
  [IsAuthenticated]`; public endpoints opt out explicitly with `permission_classes =
  [AllowAny]`. Public: health endpoints, login/register, webhooks. (This is the
  deliberate DRF inversion vs. the Express sibling's public-by-default convention.)
- Ownership: protected resource access checks the resource belongs to the caller (or
  the role permits) — return 404 for resources the caller must not know exist.

## Pagination convention

- Query params: `?page=1&limit=20`. `EnvelopePageNumberPagination`
  (`apps/core/pagination.py`): `page` ≥ 1 (default 1), `limit` 1–100 (default 20,
  `page_size_query_param = "limit"`, `max_page_size = 100`). List endpoints add their
  own filters via `django-filter`.
- Response: `meta: { page, limit, total, totalPages }` per the envelope.

## Validation convention

- Library: **DRF serializers**. One serializer per input surface in the app's
  `serializers.py`; shared base serializers live in `apps/core/`.
- Validation failure → 400 with field errors in `error.fields` and a human-readable
  `error.message`, mapped by the custom exception handler.

## Events / background jobs

- **Kafka** via `apps/events/`. Topics are grouped by aggregate in
  `apps/events/topics.py` (`user.events`, `payment.events`, …) with an
  event-name → topic map (catch-all `app.events`).
- **Transactional outbox**: publishers write domain events into the `outbox` model in
  the caller's `transaction.atomic()`; the `apps/outbox/` sweeper (a Celery beat task)
  polls and publishes to Kafka — events commit atomically with state changes.
- **Idempotency**: consumers dedupe via a `processed_events` model.
- **Queues**: Celery tasks (Redis broker) in each app's `tasks.py` for background work
  (email delivery, etc.); Celery beat for scheduled jobs.
- Domain event names, publishers, and subscribers are added by their owning app.

## Endpoint registry (living document)

Updated by the build with every endpoint they add or change; checked before adding
new ones (reuse > duplicate); audited by /review. One row per `/api/v1` endpoint.
(Ops/health endpoints — `/health`, `/health/live`, `/health/ready` — are infra, not
API endpoints, and are exempt from the registry.)

| Method | Path | Auth | Feature | Purpose |
| --- | --- | --- | --- | --- |
| _(empty — first row added by the first app feature)_ |

## Invariants

1. No `/api/v1` endpoint outside the registry.
2. No response outside the envelope (success object / error object).
3. Serializers and shared types are defined once (`serializers.py` / `apps.core`) and
   imported — never duplicated by hand.
