# Feature 07 — Message Module

- Feature ID: FEAT-07
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `express-monolith-api`

> Reference implementation (not shipped — this template contains docs only, so every
> capability starts unbuilt): **implemented** (`src/modules/message-module/`). Async
> email / SMS / Telegram delivery via RabbitMQ + worker + providers ships
> working, including the `UserSignedUp` → welcome-email subscriber. The worker +
> subscriber start at boot (disabled under `NODE_ENV=test`).

## Goal

Own outbound transactional messaging across email, SMS, and Telegram via an
async queue + worker pipeline. A request (or a domain event) queues a message;
the worker delivers it through the channel provider and records the delivery status.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /messages` + `GET /messages` + `GET /messages/:id` work; queue-based delivery via the RabbitMQ worker.
- [ ] Email (Nodemailer SMTP), SMS (Twilio), and Telegram channels deliver; provider failures record `status=failed`.
- [ ] `UserSignedUp` → welcome email: the subscriber queues delivery and dedupes via `processed_events`.
- [ ] Worker + subscriber start at boot and stay off under `NODE_ENV=test`.
- [ ] Message copy rendered through `shared/i18n`; no secrets in code.
- [ ] All SQL in repositories; responses use the envelope; errors i18n-localized.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `messages` (migration 012) — id, user_id, channel (`email`/`sms`/`telegram`), recipient_email, recipient_phone, recipient_chat_id (each channel uses only the field it needs), status (`pending`/`sent`/`failed`), body, sent_at, created_at, updated_at. There is no `to`, `template_key`, `lang`, `provider_ref`, or `error` column (a failed send is terminal via `status=failed`).

### Events emitted / consumed

- Consumed: Kafka `UserSignedUp` (welcome email), via `message.subscriber`,
  deduped through `processed_events`.
- Emitted: none.

## Notes

### Scope

#### Routes (message.controller)

- `POST /api/v1/messages` — queue a message for delivery (channel `email` | `sms` | `telegram`).
- `GET /api/v1/messages` — list (paginated) · `GET /api/v1/messages/:id` — detail.

#### Delivery pipeline

- `queueMessage(userId, dto)` → RabbitMQ work queue per channel
  (`email.jobs` / `sms.jobs` / `telegram.jobs`) → `queue/message.queue` worker →
  channel provider → delivery status persisted on the `messages` row.
- Providers (via `shared/providers`): **email** (Nodemailer SMTP), **SMS** (Twilio),
  **Telegram** (`telegram.provider.ts`; env `TELEGRAM_BOT_TOKEN` / `TELEGRAM_BOT_USERNAME` / `TELEGRAM_WEBHOOK_SECRET`).
- `sendWelcome(userId, email)` helper.
- `subscribers/message.subscriber` — consumes Kafka `UserSignedUp` and queues a
  welcome email (deduped through `processed_events`).
- i18n template rendering via `shared/i18n` (generic locales).
- Failed sends are terminal (`status=failed`) and recorded.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
