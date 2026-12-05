# Feature 05 — Payment Module

- Feature ID: FEAT-05
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `django-monolith-api`

> TO BUILD — empty project. This spec describes the planned `apps/payment`
> Django app. Stripe is the reference gateway behind a gateway abstraction.

## Goal

Own payment-gateway integration: create payment intents, list/detail
payments, refund, generate invoices (with PDF), and verify gateway webhooks.
Payments go through a gateway abstraction so additional providers can be
added without touching the service layer; Stripe is the reference adapter.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `PaymentGateway` port defined with a Stripe reference adapter; the service layer depends on the port, not on Stripe directly.
- [ ] Create intent / list / detail / refund work; ownership enforced (owner or `admin`); 404 for resources the caller must not know exist.
- [ ] Stripe webhook verifies the signature against the **raw body** and settles idempotently (idempotency key on every charge).
- [ ] Invoices: create / list / detail / PDF generation / mark-paid work.
- [ ] No raw card data stored; gateway secrets come from env only; amounts are integer minor units.
- [ ] State changes emit `payment.*` events through the outbox in the same transaction.
- [ ] All ORM access in `repositories.py`; views thin; output via serializers/envelope.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Contract

### Database tables (Django models — `apps/payment/models.py`)

- `Payment` — id, user (FK), gateway, intent_id, amount (integer minor units), currency, purpose, status, idempotency_key (unique), created_at.
- `Invoice` — id, payment (FK), pdf_url, status, created_at.

### Events

#### Emitted (via outbox → Kafka `payment.events`)
- `payment.created` · `payment.succeeded` · `payment.failed` · `payment.refunded` — { payment_id, user_id, amount, status } — consumed by analytics, audit, notification.

#### Consumed
- None.

## Notes

### Scope (DRF endpoints — `apps/payment/urls.py`)

- `POST /api/v1/payments` — create a payment intent.
- `GET /api/v1/payments` · `GET /api/v1/payments/:id` — list / detail (owner or admin).
- `POST /api/v1/payments/:id/refund` — refund a payment. Emits `payment.refunded`.
- `POST /api/v1/payments/webhook` — Stripe webhook; **raw request body** preserved for signature verification (`AllowAny`, signature-gated).
- Invoices: `POST /api/v1/invoices`, `GET /api/v1/invoices`, `GET /api/v1/invoices/:id`, `GET /api/v1/invoices/:id/pdf`, `PATCH /api/v1/invoices/:id/pay`.

#### Gateway abstraction
- A `PaymentGateway` port (protocol/ABC) in `apps/payment/services.py` with the Stripe adapter as the reference implementation; the webhook path verifies signatures per gateway. Additional adapters implement the same port.

#### Out of scope
- Non-Stripe gateway adapters (the port is defined; concrete adapters are added per project).
- Wallet/balance crediting (separate concern; payment only emits events).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
