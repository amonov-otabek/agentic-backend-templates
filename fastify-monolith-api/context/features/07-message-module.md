# Feature 07 — Message Module

- Feature ID: FEAT-07
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastify-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED (`src/modules/message-module/`)

## Goal

Own outbound transactional messaging across email, SMS, and Telegram for non-auth
flows. Messages are queued and delivered asynchronously by a worker, with per-message
delivery status tracked. A Kafka subscriber turns `UserSignedUp` into a welcome
email.

> Not a dependency of identity. Identity owns its own verification-code delivery;
> this module handles everything else (welcome, receipts, confirmations), so there
> is no FEAT-02 ↔ FEAT-07 cycle.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /messages` persists a `pending` row and enqueues the correct channel job (`email.jobs` / `sms.jobs` / `telegram.jobs`).
- [ ] The worker delivers via the provider and transitions the row to `sent`; a provider failure transitions it to `failed` (status only — no `error` column).
- [ ] `GET /messages` (paginated) + `GET /messages/:id` return delivery status; ownership/admin-gated as appropriate.
- [ ] The subscriber sends a welcome email on `UserSignedUp`, idempotently (no duplicate on redelivery).
- [ ] Worker + subscriber start at boot and are disabled under `NODE_ENV=test`.
- [ ] No secrets in code; all provider credentials from env.
- [ ] All responses use the standard envelope; lists paginated via `meta`.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (owned by this module)

- `messages` (migration 012) — `id`, `user_id`, `channel` (`email`/`sms`/`telegram`), `recipient_email`, `recipient_phone`, `recipient_chat_id` (each channel uses only the field it needs), `status` (`pending`/`sent`/`failed`), `body`, `sent_at`, `created_at`, `updated_at`. There is **no** `to`, `template_key`, `lang`, `provider_ref`, or `error` column.

### Events emitted

None.

### Events consumed

- `UserSignedUp` (Kafka, `user.events` topic) → welcome email.

## Notes

### Scope

All routes mount under `/api/v1/messages` and require authentication.

#### Messages — `/messages` (`message.routes.ts`)

- `POST /messages` — queue a message for delivery (channel `email` | `sms` | `telegram`).
- `GET /messages` — list (paginated).
- `GET /messages/:id` — detail (delivery status).

#### Channels & delivery

- Providers: `email.service.ts` (Nodemailer SMTP), `sms.service.ts` (Twilio), `telegram.service.ts` (Telegram bot).
- Delivery model: `POST /messages` persists a `messages` row (status `pending`) and enqueues a RabbitMQ job to the channel queue (`email.jobs` / `sms.jobs` / `telegram.jobs`).
- `message.queue.ts` worker consumes the job, calls the provider, and updates the row status to `sent` or `failed`. There is no `error` column — a failure is recorded only as `status='failed'`. Worker + subscriber start at boot (off under `NODE_ENV=test`, since boot is gated on `NODE_ENV !== 'test'` in `server.ts`).

#### Subscriber

- `message.subscriber.ts` consumes the `UserSignedUp` Kafka event (from the `user.events` topic) and sends a welcome email, idempotent via `processed_events`.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
