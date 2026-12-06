# Feature 07 — Message Module

- Feature ID: FEAT-07
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `nestjs-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED — async email/SMS delivery via RabbitMQ workers +
  a Kafka `UserSignedUp` → welcome-email subscriber. Worker + subscriber start
  at boot (disabled under `NODE_ENV=test`).

## Goal

Own outbound transactional messaging across email and SMS (Telegram available as
a channel) for non-auth flows, delivered asynchronously via RabbitMQ. Other
modules call it through its service interface.

> Not a dependency of identity. Identity owns its own `telegram.service` for
> phone-verification codes, so there is no FEAT-02 ↔ FEAT-07 cycle. This module
> handles everything else (welcome emails, receipts, confirmations).

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /messages` persists a `pending` row and enqueues the correct RabbitMQ queue per channel (`email.jobs` / `sms.jobs` / `telegram.jobs`); `GET /messages` + `GET /messages/:id` return correct envelopes.
- [ ] The worker delivers via the provider and updates status to `sent`; provider failures record `failed` (terminal) with the error captured.
- [ ] `message.subscriber` sends exactly one welcome email per `UserSignedUp`, idempotently (duplicate deliveries dropped via `processed_events`).
- [ ] Worker + subscriber start at boot but are disabled under `NODE_ENV=test`.
- [ ] No secrets in code — provider credentials come from env only.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `messages` — id, user_id, channel, recipient_email, recipient_phone, recipient_chat_id, status, body, sent_at, created_at, updated_at.

### Events consumed

`user.events` → `UserSignedUp` (welcome email) via `message.subscriber` on its
own Kafka consumer group; idempotent via the `processed_events` table.

## Notes

### Scope (real endpoints — all under `/api/v1`)

`message.controller` (`@Controller('messages')`):

- `POST /messages` — queue a message for delivery (channel `email` | `sms` | `telegram`, default `email`).
- `GET /messages` — paginated list · `GET /messages/:id` — detail.

Delivery model:

- `POST /messages` persists a row (status `pending`) and enqueues a RabbitMQ job
  on `email.jobs` / `sms.jobs` / `telegram.jobs` per channel; a worker picks it up →
  provider → updates status (`sent` / `failed`). Email goes through `nodemailer`
  (SMTP); SMS goes through a generic HTTP gateway via `fetch`
  (`SMS_API_KEY`/`SMS_API_SECRET`), NOT the Twilio SDK.
- `message.subscriber` consumes Kafka `UserSignedUp` and sends a welcome email
  (idempotent via `processed_events` — no duplicate welcome on Kafka rebalance).

Out of scope: project-specific SMS-provider retargeting and multi-language
template catalogs (consuming projects layer those on).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
