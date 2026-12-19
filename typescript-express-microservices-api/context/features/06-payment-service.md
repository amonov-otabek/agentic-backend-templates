# Feature 06 — Payment Service

- Feature ID: FEAT-06
- Status: todo
- Depends on: FEAT-01, FEAT-02, FEAT-03
- App: `typescript-express-microservices-api`
- Contract: pending

> Build it with "build FEAT-06"; `/review 06` records what works.

## Goal

Stand up `payment-service` as a fully standalone Express + TS microservice that owns
payment-gateway integration end to end: create payment intents, list/detail, refund,
verify provider webhooks, and issue invoices (with on-demand PDF). It owns its **own
Postgres database** (`payment_db`), its **own outbox** (`domain_events`) and
**`processed_events`**, and is reachable by clients **only through the gateway** under
`/api/v1/payments/*` and `/api/v1/invoices/*`. Stripe is the reference adapter behind a
provider enum (`manual`/`stripe`/`paypal`); no region-specific gateways.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `payment-service` boots standalone, connects ONLY to `payment_db`, runs its own numbered forward-only migrations, and exposes `/health`, `/health/live`, `/health/ready`.
- [ ] Gateway routes `/api/v1/payments/*` and `/api/v1/invoices/*` to this service; service mounts paths without the `/api/v1` prefix.
- [ ] `POST /payments` creates an intent (provider chosen per payment); `GET /payments` (paginated, caller-scoped) and `GET /payments/:id` work.
- [ ] `POST /payments/:id/refund` refunds (full/partial), serializes with `SELECT … FOR UPDATE` to prevent double-refunds, and publishes `PaymentRefunded` via the outbox.
- [ ] Stripe webhook verifies the signature against the **raw body forwarded unmodified by the gateway**; settlement is idempotent; publishes `PaymentConfirmed` via the outbox.
- [ ] Invoices: create / list / detail / on-demand PDF render (PDFKit) / mark-paid; `payment.subscriber` auto-marks the linked invoice paid on `PaymentConfirmed`.
- [ ] Stripe integrated via `shared/providers/stripe.provider.ts`; the service is testable with the provider stubbed.
- [ ] No raw card data stored; all secrets (Stripe keys, webhook secret) read from env only; amounts stored as `NUMERIC(18,2)`.
- [ ] Outbox inserts commit in the same transaction as the state change; consumers dedupe via `processed_events`; subscriber uses a distinct Kafka `groupId`.
- [ ] All SQL in repositories (raw parameterized); responses use the shared-contracts envelope; errors i18n-localized by `ErrorCode`.
- [ ] No cross-service DB access, no cross-service code imports; only `packages/shared-contracts` is shared (envelope, ErrorCode, event payload schemas).
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Events published / consumed

- Published (topic `payment.events`, via this service's transactional outbox):
  - `PaymentConfirmed`
  - `PaymentRefunded`
- Consumed:
  - `PaymentConfirmed` (topic `payment.events`) — `payment.subscriber` auto-marks the linked invoice paid.
  - `AccountDeleted` (topic `user.events`) — purge/anonymize `user_id` references (GDPR).

### DB tables owned (database: `payment_db`)

- `payments` — id (uuid PK), status (pending/confirmed/failed/refunded/partial/cancelled),
  type (cash/card/transfer), provider (manual/stripe/paypal), provider_id, user_id (bare
  reference, no FK), amount NUMERIC(18,2), currency, refunded_amount NUMERIC(18,2),
  reference_type, reference_id, description, metadata (jsonb), paid_at, created_at, updated_at.
- `invoices` — id (uuid PK), number (UNIQUE), status (draft/issued/paid/void/overdue),
  user_id (bare reference), payment_id (nullable), amount NUMERIC(18,2), currency, items
  (jsonb line items), issued_at, due_at, paid_at, created_at, updated_at — **no `pdf_url`
  column; the PDF renders on demand.**
- `domain_events` — this service's transactional outbox (id, event name, payload, status, occurred_at, published_at).
- `processed_events` — consumer idempotency ledger (event id + consumer group).

## Notes

### Scope

#### Gateway-exposed endpoints (proxied by the gateway, payment.controller handles)

Clients call these on the gateway at `/api/v1/...`; the gateway routes the `/payments`
and `/invoices` prefixes to this service. The service mounts the same paths **without**
the `/api/v1` prefix (the gateway owns the public prefix).

- `POST /api/v1/payments` — create a payment intent (provider selected per payment).
- `GET /api/v1/payments` · `GET /api/v1/payments/:id` — paginated list / detail (caller-scoped via `x-user-id`).
- `POST /api/v1/payments/:id/refund` — refund a payment (full/partial).
- `POST /api/v1/payments/webhook` — Stripe webhook. **Public** (no JWT). The gateway
  MUST forward the **raw request body** unmodified (no JSON body-parsing, no
  re-serialization) so this service can verify the Stripe signature
  (`STRIPE_WEBHOOK_SECRET`) against the exact raw bytes. Call this out in the gateway
  registry as a raw-passthrough route.
- `POST /api/v1/invoices` — create an invoice.
- `GET /api/v1/invoices` · `GET /api/v1/invoices/:id` — list / detail.
- `GET /api/v1/invoices/:id/pdf` — render the invoice PDF on demand (PDFKit; no stored `pdf_url`).
- `PATCH /api/v1/invoices/:id/pay` — mark an invoice paid.

#### Internal (not gateway-exposed)

- `shared/providers/stripe.provider.ts` — `PaymentIntent` create + `constructEvent`
  signature verification; provider selected per payment via the `provider` column.
- `shared/utils/idempotency.ts` — guards repeated create/settlement; refunds serialize
  with `SELECT … FOR UPDATE` to prevent double-refunds.
- `shared/outbox/` — `outbox.repository` + `outbox.sweeper` over this service's
  `domain_events`; the outbox insert participates in the same transaction as the state change.
- `events/subscribers/payment.subscriber.ts` — Kafka consumer (distinct `groupId`) that
  reacts to `PaymentConfirmed` (auto-marks the linked invoice paid) and to
  `AccountDeleted` (purge/anonymize this service's `user_id` references); deduped via
  `processed_events`.
- `webhooks/stripe.webhook.ts` — raw-body signature verify → settlement (idempotent).
- `/health`, `/health/live`, `/health/ready` (probes payment_db + redis + kafka).
- Out of scope: region-specific gateways (no `payme`/local processors), subscriptions/recurring billing.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
