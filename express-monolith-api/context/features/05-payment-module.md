# Feature 05 — Payment Module

- Feature ID: FEAT-05
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `express-monolith-api`

> Reference implementation (not shipped — this template contains docs only, so every
> capability starts unbuilt): **implemented + tested** (`src/modules/payment-module/`).
> `payment.service` is fully implemented (create/list/detail/refund, invoices,
> on-demand PDF), the Stripe webhook handler verifies signatures against the raw
> body, invoice PDFs render via PDFKit (`shared/utils/invoice-pdf`), `payment.subscriber`
> is a working Kafka consumer, and integration tests ship (`tests/payment.test.ts` — legacy location; moves to `test/modules/payment-module/` per FEAT-08).
> Stripe is the reference gateway; add others per project via their own provider
> + webhook.

## Goal

Own payment-gateway integration: create payment intents, list/detail, refund,
verify provider webhooks, and issue invoices (with PDF). Stripe is the reference
adapter; the gateway is abstracted so a project can add others without touching
callers.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /payments` creates an intent; `GET /payments` + `GET /payments/:id` work.
- [ ] `POST /payments/:id/refund` refunds and emits `PaymentRefunded`.
- [ ] Stripe webhook verifies the signature against the **raw body**; settlement is idempotent; emits `PaymentConfirmed`.
- [ ] Invoices: create / list / detail / PDF render on demand (PDFKit) / mark-paid.
- [ ] Stripe is integrated via `shared/providers/stripe.provider.ts`; the payment service is testable with the provider stubbed.
- [ ] No raw card data stored; secrets read from env only; amounts stored as `NUMERIC(18,2)`.
- [ ] All SQL in repositories; responses use the envelope; errors i18n-localized.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `payments` — id, status (pending/confirmed/failed/refunded/partial/cancelled), type (cash/card/transfer), provider (manual/stripe/paypal), provider_id, user_id, amount NUMERIC, currency, refunded_amount NUMERIC, reference_type, reference_id, description, metadata (jsonb), paid_at, created_at, updated_at
- `invoices` — id, number (UNIQUE), status (draft/issued/paid/void/overdue), user_id, payment_id (nullable), amount NUMERIC, currency, items (jsonb line items), issued_at, due_at, paid_at, created_at, updated_at — **no `pdf_url` column; the PDF is rendered on demand**

### Events emitted / consumed

- Emitted (topic `payment.events`): `PaymentConfirmed` · `PaymentRefunded`,
  via the transactional outbox.
- Consumed (topic `payment.events`): `payment.subscriber` reacts to
  `PaymentConfirmed` (auto-marks the linked invoice paid + in-app notification)
  and `PaymentRefunded` (in-app notification); deduped through `processed_events`.

## Notes

### Scope

#### Routes (payment.controller)

- `POST /api/v1/payments` — create a payment intent.
- `GET /api/v1/payments` · `GET /api/v1/payments/:id` — list / detail.
- `POST /api/v1/payments/:id/refund` — refund a payment.
- `POST /api/v1/payments/webhook` — Stripe webhook, **raw body** preserved for
  signature verification (`STRIPE_WEBHOOK_SECRET`), handled in `webhooks/stripe.webhook.ts`.

#### Invoices (payment.controller + invoice-pdf util)

- `POST /api/v1/invoices` — create an invoice.
- `GET /api/v1/invoices` · `GET /api/v1/invoices/:id` — list / detail.
- `GET /api/v1/invoices/:id/pdf` — render the invoice PDF (PDFKit).
- `PATCH /api/v1/invoices/:id/pay` — mark an invoice paid.

#### Gateway handling

- Stripe is integrated directly through `shared/providers/stripe.provider.ts`
  (PaymentIntent create + `constructEvent` signature verification). The provider
  is selected per payment via the `provider` column (`manual`/`stripe`/`paypal`).
- Idempotency helper (`shared/utils/idempotency.ts`) guards repeated operations;
  refunds serialize access with `SELECT … FOR UPDATE` to prevent double-refunds.
- Not yet implemented / build-out note: there is **no** `PaymentGatewayPort`
  interface in the codebase today. If a project wants a formal port abstraction
  to add non-Stripe gateways, that is net-new work — do not assume it exists.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
