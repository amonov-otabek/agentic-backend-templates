# Feature 05 — Payment Module

- Feature ID: FEAT-05
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastify-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED + tested (`src/modules/payment-module/` — routes mounted, Stripe + manual providers, subscriber live, `tests/payment.test.ts` — legacy location; moves to `test/modules/payment-module/` per FEAT-08)

## Goal

Own payment-gateway integration: create and track payment intents, process
refunds, verify gateway webhooks, and generate invoices with PDF rendering. Stripe
is the reference gateway, wrapped behind a gateway-port abstraction so additional
providers can be added without touching callers.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /payments` records a `manual` payment as `confirmed` (emitting `PaymentConfirmed`) and a `stripe` payment as `pending` via a PaymentIntent.
- [ ] `GET /payments` / `:id` are ownership-checked; a payment the caller doesn't own → 404.
- [ ] `POST /payments/:id/refund` refunds (requires `payments:manage`) and emits `PaymentRefunded`.
- [ ] `POST /payments/webhook` verifies the Stripe signature against the **raw body** when present, else accepts the `x-webhook-secret` header fallback; invalid Stripe signature → 400; missing/unset secret → 404; settlement is deduped.
- [ ] Invoices: create / list / detail / mark-paid; `GET /invoices/:id/pdf` streams a PDFKit-rendered `application/pdf` buffer (no Cloudinary).
- [ ] No raw card data stored; all gateway secrets from env only.
- [ ] All responses use the standard envelope; lists paginated via `meta`.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (owned by this module)

- `payments` (migration 018) — `id`, `status` (`pending`/`confirmed`/`failed`/`refunded`/`partial`/`cancelled`), `type` (`cash`/`card`/`transfer`), `provider` (`manual`/`stripe`/`paypal`), `provider_id`, `user_id`, `amount`, `currency`, `refunded_amount`, `reference_type`, `reference_id`, `description`, `metadata` (jsonb), `paid_at`, `created_at`, `updated_at`. There is **no** `gateway`, `intent_id`, `purpose`, or `idempotency_key` column.
- `invoices` (migration 019) — `id`, `number` (unique), `status` (`draft`/`issued`/`paid`/`void`/`overdue`), `user_id`, `payment_id`, `amount`, `currency`, `items` (jsonb), `issued_at`, `due_at`, `paid_at`, `created_at`, `updated_at`. There is **no** `pdf_url` column (PDFs are rendered on demand).

### Events emitted

PascalCase, published via `payment.publisher.ts` to the `payment.events` topic
through the transactional outbox (both methods take a `PoolClient` and write into
`domain_events`; the sweeper publishes them):

- `PaymentConfirmed` · `PaymentRefunded`. (There is no `PaymentSucceeded` or `PaymentFailed`.)

### Events consumed

`payment.events` — `payment.subscriber.ts` consumes its own emitted `PaymentConfirmed`
(auto-marks a referenced invoice paid + notifies the user) and `PaymentRefunded`
(notifies the user), deduped via `processed_events`. It does not consume gateway
webhooks via Kafka — webhooks hit the HTTP endpoint directly.

## Notes

### Scope

All routes mount under `/api/v1` and are fully wired (create, refund, invoices,
webhook). The webhook is public; management actions require `payments:manage`.

#### Payments — `/payments` (`payment.routes.ts`)

- `POST /payments` — record/initiate a payment (manual → confirmed immediately; stripe → pending PaymentIntent). Authenticated.
- `GET /payments` — list the caller's payments (paginated).
- `GET /payments/:id` — payment detail (ownership-checked → 404 if not the caller's).
- `POST /payments/:id/refund` — refund partially or fully (requires `payments:manage`). Emits `PaymentRefunded`.

#### Webhook — `/payments/webhook` (`stripe.webhook.ts`)

- `POST /payments/webhook` — public. If a `stripe-signature` header is present and `STRIPE_WEBHOOK_SECRET` is set, the Stripe signature is verified against the **raw request body** (`request.rawBody`). Otherwise it falls back to an `x-webhook-secret` header that must equal `STRIPE_WEBHOOK_SECRET` (unset secret → 404). Settlement notifies the user and auto-pays a linked invoice; deduped via `processed_events`.

#### Invoices — `/invoices`

- `POST /invoices` — issue an invoice (amount = sum of items; requires `payments:manage`).
- `GET /invoices` · `GET /invoices/:id` — list / detail (ownership-checked).
- `GET /invoices/:id/pdf` — stream the invoice PDF rendered by PDFKit (`shared/utils/invoice-pdf.ts`) as an `application/pdf` buffer. **Not** stored in or served from Cloudinary — the PDF is generated on demand. (Cloudinary is used only for profile avatars.)
- `PATCH /invoices/:id/pay` — mark an invoice paid (requires `payments:manage`).

#### Provider

- The Stripe integration lives in `shared/providers/stripe.provider.ts` and is called directly by the payment service (there is no `PaymentGatewayPort` interface in the code). The `payments.provider` column (`manual`/`stripe`/`paypal`) selects behaviour; `manual` confirms immediately, `stripe` creates a PaymentIntent.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
