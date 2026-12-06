# Feature 05 — Payment Module

- Feature ID: FEAT-05
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `nestjs-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED — all 9 payment + invoice routes work, the Stripe
  webhook verifies signatures against the raw body, payments publish
  `PaymentConfirmed` / `PaymentRefunded`, and the payment subscriber is wired at boot
  in `main.ts`. KNOWN GAPS: there are **no tests** (`tests/` is empty), there is **no
  `PaymentGatewayPort` abstraction** (the service calls Stripe directly), and there is
  **no per-charge idempotency key** (the idempotency util only dedupes events). Build
  those out.

## Goal

Own payment-gateway integration and invoicing: create payment intents through a
gateway abstraction (Stripe as the reference adapter), handle refunds, verify
signed webhooks against the raw request body, and issue PDF invoices.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] BUILD-OUT: a `PaymentGatewayPort` interface exists with Stripe as the reference adapter; new gateways can implement the same port without changing the service. (Not present today — Stripe is called directly.)
- [ ] `POST /payments` creates a payment intent through the Stripe provider. (BUILD-OUT: add a per-charge idempotency key so duplicate submissions do not double-charge — the current idempotency util only dedupes events, not charges.)
- [ ] `POST /payments/webhook` verifies the Stripe signature against the **raw** request body (or matches the manual `x-webhook-secret`) and is idempotent; valid events settle payments and emit `PaymentConfirmed`.
- [ ] `POST /payments/:id/refund` refunds and emits `PaymentRefunded`; refunded amount tracked.
- [ ] Invoices: create / list / detail / mark-paid / PDF render via PDFKit.
- [ ] No raw card data is stored; all secrets come from env only.
- [ ] Mutating routes are RBAC-gated (`PAYMENTS_MANAGE`); the webhook is `@Public()`.
- [ ] BUILD-OUT: tests. The payment module currently has **no tests** (`tests/` is empty) — add them at `test/modules/payment-module/**` (`*.spec.ts`, mirroring `src/modules/payment-module/`). Lint, typecheck, and native build pass.

## Contract

### Database tables (this module owns)

- `payments` — id, status, type, provider, provider_id, user_id, amount, currency, refunded_amount, reference_type, reference_id, description, metadata(jsonb), paid_at, created_at, updated_at.
- `invoices` — id, number(unique), status, user_id, payment_id, amount, currency, items(jsonb), issued_at, due_at, paid_at, created_at, updated_at.

### Events emitted

Published directly via `eventService.publish()` → `producer.send()` → Kafka topic
`payment.events` (no outbox):

- `PaymentConfirmed` — on successful settlement (webhook).
- `PaymentRefunded` — on refund.

## Notes

### Scope (real endpoints — all under `/api/v1`)

`payment.controller` (`@Controller()`):

- `POST /payments/webhook` — `@Public()` provider webhook with two paths: a real Stripe `stripe-signature` header is verified against the **raw body** (Fastify content-type parser preserves it) using `STRIPE_WEBHOOK_SECRET`; otherwise a manual `x-webhook-secret` header is matched against the same `STRIPE_WEBHOOK_SECRET` value.
- `POST /payments` — create a payment intent.
- `GET /payments` · `GET /payments/:id` — list / detail.
- `POST /payments/:id/refund` — refund (`@RequirePermissions(PAYMENTS_MANAGE)`); emits `PaymentRefunded`.
- `POST /invoices` — create invoice (`PAYMENTS_MANAGE`).
- `GET /invoices` · `GET /invoices/:id` — list / detail.
- `GET /invoices/:id/pdf` — render the invoice PDF (PDFKit util).
- `PATCH /invoices/:id/pay` — mark invoice paid (`PAYMENTS_MANAGE`).

Build-out work (NOT in the template today):

- Wrap the Stripe provider behind a `PaymentGatewayPort` interface so additional
  gateways can implement the same port; Stripe is the reference adapter. (No such port
  exists yet — `shared/providers/stripe.provider.ts` is called directly.)
- Per-charge idempotency keys. Note `shared/utils/idempotency.ts` only dedupes consumed
  *events* (`processed_events` table) — it does NOT provide charge idempotency.

Out of scope: any project-specific gateways, wallet top-up/withdraw, or
domain-specific fees.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
