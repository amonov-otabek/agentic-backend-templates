# Feature 06 — Notification Module

- Feature ID: FEAT-06
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `express-monolith-api`

> Reference implementation (not shipped — this template contains docs only, so every
> capability starts unbuilt): **implemented + tested** (`src/modules/notification-module/`).
> `notification.controller` + `notification.service` are real, in-app + real-time
> WebSocket push works (Socket.IO via `shared/providers/realtime.provider.ts`),
> `notification.subscriber` is a working Kafka consumer, and integration tests
> ship (`tests/notification.test.ts` — legacy location; moves to `test/modules/notification-module/` per FEAT-08). Note: `queue/notification.queue.ts` is a
> stub (`export {}`) — async email/SMS delivery goes through the **message
> module's** RabbitMQ queues, not a notification.jobs worker.

## Goal

Own push and in-app notifications plus per-user notification preferences. Listen
to domain events, deliver push + in-app notifications, and serve the in-app feed
with unread/read state.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Routes work: feed, `unread-count`, `read-all`, `:id/read`, preferences GET/PUT.
- [ ] In-app feed delivers (with real-time WebSocket push) and mark-read updates `read_at`/`is_read`; unread-count is accurate.
- [ ] Per-user preferences (per-channel booleans email/sms/push/in_app) persist and gate delivery.
- [ ] `notification.subscriber` reacts to domain events and fans out delivery (in-app + WebSocket + message-module email/SMS); deduped via `processed_events`.
- [ ] Notification copy rendered through `shared/i18n`.
- [ ] All SQL in repositories; responses use the envelope; errors i18n-localized.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `notifications` — id, user_id, type, title, body, data (jsonb), is_read, read_at, created_at, updated_at
- `notification_preferences` — user_id (PK), and per-channel boolean opt-ins: email, sms, push, in_app, created_at, updated_at

### Events emitted / consumed

- Consumed (topic `user.events`): `UserSignedUp`, `PasswordChanged`, `RoleAssigned`
  via `notification.subscriber` (deduped through `processed_events`).
- Emitted: none.

## Notes

### Scope

#### Routes (notification.controller)

- `POST /api/v1/notifications` — create/dispatch a notification.
- `GET /api/v1/notifications` — paginated in-app feed.
- `GET /api/v1/notifications/unread-count`.
- `PATCH /api/v1/notifications/read-all` · `PATCH /api/v1/notifications/:id/read`.
- `GET /api/v1/notifications/preferences` · `PUT /api/v1/notifications/preferences`.

#### Pipeline

- In-app persistence + real-time WebSocket push (Socket.IO room per `userId` via
  `shared/providers/realtime.provider.ts`). `subscribers/notification.subscriber`
  consumes topic `user.events` (`UserSignedUp`→welcome, `PasswordChanged`→security,
  `RoleAssigned`→account) and calls `notifyUser()`, which respects per-channel
  preferences and fans out (in-app persist + WebSocket push + email/SMS via the
  message module). `queue/notification.queue.ts` is a stub — there is no
  notification.jobs worker.
- i18n template rendering via `shared/i18n` (generic locales).
- Out of scope: project-specific reminder scheduling and routing rules — added per project.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
