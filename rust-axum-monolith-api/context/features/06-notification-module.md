# Feature 06 — Notification Module

- Feature ID: FEAT-06
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `rust-axum-monolith-api`
- Contract: pending

> Build it with "build FEAT-06"; `/review 06` records what works. Code in `src/modules/notification/`, specs in `test/modules/notification/`.

## Goal

Own push and in-app notifications plus per-user preferences: listen to domain events,
deliver in-app notifications with real-time push, and serve the feed with unread/read state.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Routes work: feed (paginated), `unread-count`, `read-all`, `:id/read`, preferences `GET`/`PUT`.
- [ ] New notifications are pushed in real time over Axum WebSocket (JWT on the upgrade); mark-read updates `read_at`; unread-count is accurate.
- [ ] Per-user preferences (email / sms / push / in_app booleans) persist and gate delivery.
- [ ] The subscriber (`src/modules/notification/subscriber.rs`) fans out delivery for domain events; deduped via `processed_events`.
- [ ] Notification copy is rendered through `shared/i18n` in the user's language.
- [ ] Responses use the envelope; all SQL in `repository.rs` via `sqlx::query_as!`.
- [ ] fmt, clippy (`-D warnings`), `cargo build --release`, and `cargo test --test spec` pass.

## Contract

### Database tables (this module owns)

- `notifications` — id, user_id, type, title, body, data (jsonb), read_at, created_at, updated_at
- `notification_preferences` — user_id (PK), email, sms, push, in_app (booleans), created_at, updated_at

### Events emitted / consumed

- Consumed (topic `user.events`, `payment.events`): `UserSignedUp`, `PasswordChanged`,
  `RoleAssigned`, `PaymentConfirmed`, `PaymentRefunded`.
- Emitted: none (email/SMS delivery is requested from the message module by queue).

## Notes

### Rules

- One WebSocket hub per process; with several instances, fan-out goes through Redis pub/sub.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
