# Feature 05 — Payment Module

- Feature ID: FEAT-05
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `rust-axum-monolith-api`
- Contract: pending

> Build it with "build FEAT-05"; `/review 05` records what works. Code in `src/modules/payment/`, specs in `test/modules/payment/`.

## Goal

Own payment-gateway integration and invoicing: create payment intents through a gateway
abstraction (Stripe as the reference adapter), list / detail, refund, verify signed
webhooks against the raw body, and issue invoices with an on-demand PDF.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] A `PaymentGateway` abstraction exists with Stripe (`src/shared/providers/stripe.rs`) as the reference adapter; the service is testable with the gateway mocked.
- [ ] `POST /payments` creates an intent with a per-request idempotency key (no double charge on retry); `GET /payments` + `GET /payments/:id` work.
- [ ] `POST /payments/:id/refund` refunds (row locked with `SELECT … FOR UPDATE`, no double refund) and emits `PaymentRefunded`.
- [ ] `POST /payments/webhook` verifies the Stripe signature against `axum::body::Bytes`; settlement is idempotent and emits `PaymentConfirmed`.
- [ ] Invoices: create / list / detail / mark-paid, and `GET /invoices/:id/pdf` rendered on demand with `printpdf` (rendered in `spawn_blocking`).
- [ ] No raw card data stored; secrets from env only; amounts stored as `BIGINT` minor units + `currency`.
- [ ] Mutating routes require the `PAYMENTS_MANAGE` permission; the webhook is public.
- [ ] fmt, clippy (`-D warnings`), `cargo build --release`, and `cargo test --test spec` pass.

## Contract

### Database tables (this module owns)

- `payments` — id, status (pending/confirmed/failed/refunded/partial/cancelled), provider (manual/stripe), provider_id, idempotency_key (UNIQUE), user_id, amount_minor BIGINT, currency, refunded_minor BIGINT, reference_type, reference_id, description, metadata (jsonb), paid_at, created_at, updated_at
- `invoices` — id, number (UNIQUE), status (draft/issued/paid/void/overdue), user_id, payment_id (nullable), amount_minor BIGINT, currency, items (jsonb), issued_at, due_at, paid_at, created_at, updated_at — no stored PDF; rendered on demand

### Events emitted / consumed

- Emitted (topic `payment.events`): `PaymentConfirmed` · `PaymentRefunded`, via the outbox.
- Consumed (topic `payment.events`): the module's own subscriber marks the linked invoice
  paid on `PaymentConfirmed`; deduped through `processed_events`.

## Notes

### Rules

- Money is never a float anywhere: minor units in the database, the API and the code.
- Adding another gateway means a new adapter behind `PaymentGateway`; callers never change.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
