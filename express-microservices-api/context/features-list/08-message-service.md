# Feature 08 — Message Service

- Feature ID: FEAT-08
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: FEAT-01, FEAT-02, FEAT-03

> Template state: kit-only spec. `services/message-service/` is a standalone Express
> app with its **own** Postgres database (`message_db`), its own outbox
> (`domain_events`) and idempotency (`processed_events`) tables, and its own RabbitMQ
> work queues + worker + providers. The gateway routes `/api/v1/messages/*` here. The
> worker + subscribers start at boot and stay off under `NODE_ENV=test`.

## Goal

Own outbound transactional messaging (email, SMS, Telegram) as an isolated service.
A gateway request — or a consumed domain event — queues a message; a RabbitMQ worker
delivers it through the channel provider and records the delivery status on this
service's own `messages` table. No other service touches `message_db`.

## Scope

### Service boundaries (HARD)

- Standalone Express app under `services/message-service/`, its own deployable, its
  own Postgres database `message_db` (connect only to it — no cross-service DB access,
  no joins, no shared tables). `user_id` is stored as a bare reference, never a FK.
- Mounts module routers **bare** (no `/api/v1` prefix); the gateway owns the public
  prefix and proxies `/api/v1/messages/*` to this service (`service-registry.ts`).
- Reads identity from the gateway-injected `x-user-id` / `x-roles` headers via the
  identity-header middleware; it does not re-verify the raw JWT. Strips any
  client-supplied identity headers so only the gateway can set them.
- Imports cross-service contracts only from `@app/shared-contracts` (envelope,
  `ErrorCode`/i18n keys, event payload schemas) — never another service's code.

### Routes (message.controller — gateway path `/api/v1/messages`)

- `POST /api/v1/messages` — queue a message for delivery (channel `email` | `sms` | `telegram`).
- `GET /api/v1/messages` — list the caller's messages (paginated `?page&limit`).
- `GET /api/v1/messages/:id` — detail; ownership-checked (404 for resources the caller must not see).

### Delivery pipeline

- `queueMessage(userId, dto)` inserts a `pending` row, then enqueues a job onto the
  per-channel RabbitMQ work queue (`email.jobs` / `sms.jobs` / `telegram.jobs`).
- `queues/message.queue` worker consumes jobs → calls the channel provider → updates
  the row's `status` (`sent` + `sent_at`, or `failed`) and `updated_at`.
- Providers (via `shared/providers`): **email** (Nodemailer SMTP), **SMS** (Twilio),
  **Telegram** (`telegram.provider.ts`; env `TELEGRAM_BOT_TOKEN` /
  `TELEGRAM_BOT_USERNAME` / `TELEGRAM_WEBHOOK_SECRET`). Each integration dep lives in
  this service only, not at the repo root.
- `sendWelcome(userId, email)` helper queues a welcome email.
- Failed sends are terminal (`status=failed`) and recorded — there is no `error`
  column and no automatic retry beyond RabbitMQ redelivery semantics.
- Message copy is rendered through `shared/i18n` using keys from shared-contracts.

### Event consumption (events-first)

- `subscribers/message.subscriber` consumes Kafka `UserSignedUp` (topic `user.events`)
  and queues a welcome email via `sendWelcome`. The inbound payload is validated
  against the `@app/shared-contracts` `UserSignedUp` schema before any side effect.
- Idempotent: deduped via **this service's** `processed_events` table, using a distinct
  Kafka consumer `groupId` for this subscriber; the subscriber creates its topic
  (idempotent) before subscribing.
- Worker + subscriber start at boot in `server.ts` and stay **off** under `NODE_ENV=test`.

### Out of scope

- In-app notifications and notification preferences (owned by notification-service).
- Receipt/notice emails driven by `PaymentConfirmed` / `PasswordChanged` — add those
  subscribers only when their producing features are scoped.

## Events emitted / consumed

- Consumed: Kafka `UserSignedUp` (`user.events`) → welcome email, deduped via this
  service's `processed_events`.
- Emitted: none in this feature. (The standard `domain_events` outbox + sweeper still
  ship so future emitted events commit atomically with state changes.)

## Database tables (this service owns — `message_db`)

- `messages` — `id` (`uuid_generate_v4()` PK), `user_id` (bare reference, no FK),
  `channel` (`email` | `sms` | `telegram`), `recipient_email`, `recipient_phone`,
  `recipient_chat_id` (each channel uses only the field it needs), `status`
  (`pending` | `sent` | `failed`), `body`, `sent_at` (`TIMESTAMPTZ`, nullable),
  `created_at` / `updated_at` (`TIMESTAMPTZ`). There is **no** `to`, `template_key`,
  `lang`, `provider_ref`, or `error` column — a failed send is terminal via `status=failed`.
- `domain_events` (outbox) and `processed_events` (idempotency) — the standard
  per-service tables, in this service's own numbered, forward-only migrations.

## Acceptance criteria

- [ ] `POST /api/v1/messages` + `GET /api/v1/messages` + `GET /api/v1/messages/:id` work through the gateway; queue-based delivery via the RabbitMQ worker.
- [ ] Email (Nodemailer SMTP), SMS (Twilio), and Telegram channels deliver; provider failures record `status=failed` (terminal).
- [ ] `UserSignedUp` → welcome email: the subscriber validates the shared-contracts payload, queues delivery, and dedupes via this service's `processed_events` (distinct consumer `groupId`).
- [ ] Worker + subscriber start at boot and stay off under `NODE_ENV=test`.
- [ ] Connects only to `message_db`; `user_id` stored as a bare reference; no cross-service DB access or code imports (contracts come from `@app/shared-contracts`).
- [ ] Routers mounted bare; gateway proxies `/api/v1/messages/*`; identity read from `x-user-id`/`x-roles`, not the raw JWT; ownership enforced (404 on foreign resources).
- [ ] `messages` table matches the real schema above (no `to`/`template_key`/`lang`/`provider_ref`/`error`); migrations forward-only and idempotent; `domain_events` + `processed_events` present.
- [ ] All SQL in repositories (parameterized); responses use the envelope; errors i18n-localized via shared-contracts keys; no secrets in code.
- [ ] Lint, typecheck, native build, and tests pass.

## Tasks

<!-- Left for /parse-features to decompose. Cover: service scaffold (server.ts +
     configs + own pg pool for message_db), migrations (messages + domain_events +
     processed_events), repository/service/controller/routes, validators, the
     per-channel RabbitMQ queues + worker + providers (email/sms/telegram), the
     UserSignedUp subscriber with processed_events dedupe, gateway route registration
     for /api/v1/messages, and i18n keys in shared-contracts. -->
