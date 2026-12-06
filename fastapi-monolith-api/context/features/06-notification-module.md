# Feature 06 — Notification Module

- Feature ID: FEAT-06
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastapi-monolith-api`

> TO BUILD on the FastAPI foundation. Owns push + in-app notifications and
> per-user notification preferences.

## Goal

Own push notifications, the in-app notification feed, and per-user delivery
preferences. Listens to domain events and delivers push + in-app notifications,
respecting each user's channel preferences.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Routes work: feed, unread-count, read-all, `{id}/read`, preferences GET/PUT.
- [ ] Push delivery + in-app feed work; mark-read updates `read_at`.
- [ ] Per-user preferences + routing rules are persisted and honored at dispatch.
- [ ] The subscriber reacts to consumed domain events and enqueues delivery; duplicates deduped via `processed_events`.
- [ ] Notification bodies are localized through `shared/i18n`.
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Contract

### Database tables (SQLAlchemy models — this module owns)

- `notifications` — id, user_id, type, title, body, data(jsonb), read_at, created_at
- `notification_preferences` — id, user_id, channels(jsonb), routing_rules(jsonb)

### Events consumed

`user.registered` · `user.suspended` · `payment.succeeded` · `payment.refunded` (and other domain events as modules land).

### Events emitted

None (delivery sink).

## Notes

### Scope

#### Router — prefix `/api/v1/notifications`

- `POST /notifications` — create/dispatch a notification.
- `GET /notifications` — paginated in-app feed.
- `GET /notifications/unread-count`.
- `PATCH /notifications/read-all` · `PATCH /notifications/{id}/read`.
- `GET /notifications/preferences` · `PUT /notifications/preferences`.

#### Delivery

- Push delivery via the push provider + in-app feed persistence.
- A queue worker (`queue/notification.queue`, aio-pika/Celery) handles async dispatch.
- A Kafka subscriber (`subscribers/notification.subscriber`) reacts to domain events (e.g. `user.registered` → welcome, `user.suspended` → notice).
- Templates rendered through `shared/i18n` (localized per user language preference).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
