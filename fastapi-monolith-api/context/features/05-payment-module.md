# Feature 05 — Payment Module

- Feature ID: FEAT-05
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastapi-monolith-api`

> TO BUILD on the FastAPI foundation. Owns payment-gateway integration,
> invoices, refunds, and webhook settlement behind a gateway abstraction.

## Goal

Own payment processing: create payment intents, issue refunds, manage invoices,
and settle gateway webhooks idempotently. A `PaymentGatewayPort` abstraction
wraps the gateway so adapters are swappable; Stripe is the reference adapter.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /payments` creates an intent via the gateway port; Stripe is the reference adapter.
- [ ] `POST /payments/{id}/refund` issues a refund and emits `payment.refunded`.
- [ ] Invoices CRUD + PDF + mark-paid work.
- [ ] The webhook route reads the raw body bytes and verifies the Stripe signature before parsing; invalid signature → 400.
- [ ] Webhook settlement is idempotent (idempotency keys / `processed_events`); replays do not double-apply.
- [ ] No raw card data is stored; gateway secrets come from env only.
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Contract

### Database tables (SQLAlchemy models — this module owns)

- `payments` — id, user_id, gateway, intent_id, amount, currency, purpose, status, idempotency_key, created_at
- `invoices` — id, payment_id, pdf_url, status, created_at

### Events emitted

`payment.succeeded` · `payment.failed` · `payment.refunded` — consumed by analytics + audit + notification.

### Events consumed

None directly (gateway webhooks drive settlement).

## Notes

### Scope

#### Router — prefix `/api/v1/payments`

- `POST /payments` — create a payment intent.
- `GET /payments` · `GET /payments/{id}` — list / detail (paginated).
- `POST /payments/{id}/refund` — refund a payment.
- `POST /payments/webhook` — Stripe webhook; the route reads the **raw request body** (bytes) and verifies the signature against `STRIPE_WEBHOOK_SECRET` before parsing. Public route.

#### Invoices — router prefix `/api/v1/invoices`

- `POST /invoices` · `GET /invoices` · `GET /invoices/{id}` · `GET /invoices/{id}/pdf` · `PATCH /invoices/{id}/pay`.

#### Gateway abstraction

- `service/gateway_port.py` defines `PaymentGatewayPort` (create intent, refund, verify webhook).
- `service/stripe_gateway.py` is the reference adapter; additional gateways implement the same port. Idempotency keys on every charge (`shared/utils/idempotency.py`).
- Reconciliation report endpoint for admins; no raw card data stored — secrets from env only.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
