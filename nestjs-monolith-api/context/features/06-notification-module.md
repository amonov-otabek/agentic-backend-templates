# Feature 06 — Notification Module

- Feature ID: FEAT-06
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `nestjs-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED — all 7 endpoints work, the `notification.subscriber`
  (Kafka) is wired at boot in `main.ts`, and there is a real test
  (`tests/notification.spec.ts` — legacy location; moves to `test/modules/notification-module/` per FEAT-08). Delivery is **synchronous** (DB persist + WebSocket
  push via `realtimeProvider.pushToUser` + an inline `messageService.queueMessage` for
  email/SMS). KNOWN GAP: `queue/notification.queue.ts` is an empty `export {}` and the
  `QueueName.NOTIFICATION` (`notification.jobs`) RabbitMQ queue is dead/unused.

## Goal

Own push + in-app notifications and per-user notification preferences. Listen to
domain events (e.g. identity), deliver push notifications, and serve an in-app
feed with read state.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Feed, unread-count, read-all, and `:id/read` work and are scoped to the current user.
- [ ] `POST /notifications` persists the in-app row and delivers synchronously (WebSocket push + inline email/SMS enqueue). NOTE: there is no RabbitMQ worker — `notification.queue` is a dead stub; do not assert async RabbitMQ delivery.
- [ ] `GET /preferences` / `PUT /preferences` persist per-user channel preferences (email/sms/push/in_app); delivery respects them.
- [ ] `notification.subscriber` reacts to relevant domain events idempotently.
- [ ] `POST /notifications` is RBAC-gated (`NOTIFICATIONS_CREATE`); feed/preferences are owner-scoped.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `notifications` — id, user_id, type, title, body, data(jsonb), is_read, read_at, created_at, updated_at.
- `notification_preferences` — user_id (PK), email, sms, push, in_app, created_at, updated_at.

### Events consumed

`user.events` (e.g. `UserSignedUp` for a welcome notification, `PasswordChanged`)
via `notification.subscriber`; idempotent via `processed_events`. Delivery is
synchronous (see above) — the `notification.jobs` RabbitMQ queue is dead/unused.

## Notes

### Scope (real endpoints — all under `/api/v1`)

`notification.controller` (`@Controller('notifications')`):

- `POST /notifications` — create/dispatch a notification (`@RequirePermissions(NOTIFICATIONS_CREATE)`).
- `GET /notifications` — paginated in-app feed for the current user.
- `GET /notifications/unread-count`.
- `PATCH /notifications/read-all` · `PATCH /notifications/:id/read`.
- `GET /notifications/preferences` · `PUT /notifications/preferences`.
- In-app feed + push delivery handled synchronously in the service (DB row +
  `realtimeProvider.pushToUser` WebSocket frame + inline `messageService.queueMessage`
  for the email/SMS channels). `notification.subscriber` (Kafka consumer) reacts to
  domain events. The `notification.queue` (RabbitMQ) is NOT used — it is a dead stub.

Out of scope: domain-specific reminder scheduling and project-specific event
subscribers (those are added by consuming projects).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
