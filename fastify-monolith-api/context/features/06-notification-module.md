# Feature 06 — Notification Module

- Feature ID: FEAT-06
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastify-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED + tested (`src/modules/notification-module/` — routes mounted, subscriber live, `tests/notification.test.ts` — legacy location; moves to `test/modules/notification-module/` per FEAT-08)

## Goal

Own push and in-app notifications plus per-user notification preferences. Listen to
domain events, persist an in-app feed, deliver push, and let users manage their
preferences.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /notifications` creates a notification and dispatches it synchronously (in-app persist + WebSocket push + email/sms via the message module), honoring preferences.
- [ ] `GET /notifications` returns the caller's paginated feed; `GET /notifications/unread-count` is correct.
- [ ] `PATCH /notifications/read-all` and `PATCH /notifications/:id/read` set `is_read`/`read_at`; `:id/read` is ownership-checked.
- [ ] `GET /notifications/preferences` / `PUT /notifications/preferences` read and persist per-user preferences (keyed by `user_id`).
- [ ] `notification.subscriber` creates a welcome in-app notification on `UserSignedUp`, honoring preferences; processing is idempotent via `processed_events`.
- [ ] All responses use the standard envelope; the feed is paginated via `meta`.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (owned by this module)

- `notifications` (migration 013) — `id`, `user_id`, `type`, `title`, `body`, `data` (jsonb), `is_read`, `read_at`, `created_at`, `updated_at`.
- `notification_preferences` (migration 021) — primary key is `user_id` (there is **no** `id` column); boolean `email`, `sms`, `push`, `in_app` (all default true), `created_at`, `updated_at`. Absence of a row means all channels enabled.

### Events emitted

None.

### Events consumed

`user.events` — the subscriber maps `UserSignedUp` to a welcome in-app notification
(idempotent via `processed_events`). It consumes only the user topic.

## Notes

### Scope

All routes mount under `/api/v1/notifications` and require authentication. Feed,
unread-count, read, read-all, preferences GET/PUT, create/dispatch, and the
subscriber are all wired.

#### Notifications — `/notifications` (`notification.routes.ts`)

- `POST /notifications` — create / dispatch a notification.
- `GET /notifications` — paginated in-app feed.
- `GET /notifications/unread-count` — unread badge count.
- `PATCH /notifications/read-all` — mark all read.
- `PATCH /notifications/:id/read` — mark one read.
- `GET /notifications/preferences` · `PUT /notifications/preferences` — read / update per-user preferences.

#### Delivery (synchronous — NO BullMQ queue)

- There is **no** BullMQ/Redis notification queue. `notification.queue.ts` is an empty
  placeholder (`export {}`), and `QueueName.NOTIFICATION = 'notification.jobs'` is
  defined but unused. Delivery happens synchronously in `notification.service.ts`:
  in-app rows persist to `notifications`, push is sent over WebSocket
  (`@fastify/websocket`), and `email`/`sms` are delegated to the **message module**
  (`messageService.queueMessage`) which uses RabbitMQ. Channels are gated by the
  user's `notification_preferences`.
- `notification.subscriber.ts` consumes the `user.events` Kafka topic (e.g.
  `UserSignedUp` → welcome in-app notification), deduped via `processed_events`.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
