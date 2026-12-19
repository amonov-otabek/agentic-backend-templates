# Feature 07 — Message Module

- Feature ID: FEAT-07
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `rust-axum-monolith-api`
- Contract: pending

> Build it with "build FEAT-07"; `/review 07` records what works. Code in `src/modules/message/`, specs in `test/modules/message/`.

## Goal

Own outbound transactional messaging across email, SMS and Telegram via a queue + worker
pipeline: a request or a domain event queues a message; the worker delivers it and records
the delivery status.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /messages` + `GET /messages` + `GET /messages/:id` work; delivery goes through the `lapin` RabbitMQ worker.
- [ ] Email (`lettre` (SMTP)), SMS (Twilio) and Telegram channels deliver; a provider failure records `status=failed` after the retry limit.
- [ ] `UserSignedUp` → welcome email: the subscriber (`src/modules/message/subscriber.rs`) queues delivery and dedupes via `processed_events`.
- [ ] Worker and subscriber start at boot and stay off under `APP_ENV=test`.
- [ ] Message copy rendered through `shared/i18n`; no secrets in code.
- [ ] Responses use the envelope; all SQL in `repository.rs` via `sqlx::query_as!`.
- [ ] fmt, clippy (`-D warnings`), `cargo build --release`, and `cargo test --test spec` pass.

## Contract

### Database tables (this module owns)

- `messages` — id, user_id, channel (email/sms/telegram), recipient_email, recipient_phone, recipient_chat_id, status (pending/sent/failed), body, attempts, sent_at, created_at, updated_at

### Events emitted / consumed

- Consumed: `UserSignedUp` (welcome email), deduped through `processed_events`.
- Emitted: none.

## Notes

### Rules

- Retries use exponential backoff (max 5 attempts) through a dead-letter queue, never a busy loop.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
