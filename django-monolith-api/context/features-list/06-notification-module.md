# Feature 06 — Notification Module

- Feature ID: FEAT-06
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: FEAT-02 (identity)

> TO BUILD — empty project. This spec describes the planned `apps/notification`
> Django app.

## Goal

Own push + in-app notifications and per-user notification preferences.
Listens to domain events and delivers push notifications plus an in-app feed,
with unread counts and read/read-all controls.

## Scope (DRF endpoints — `apps/notification/urls.py`)

- `POST /api/v1/notifications` — create/dispatch a notification.
- `GET /api/v1/notifications` — paginated in-app feed (current user).
- `GET /api/v1/notifications/unread-count`.
- `PATCH /api/v1/notifications/read-all` · `PATCH /api/v1/notifications/:id/read`.
- `GET /api/v1/notifications/preferences` · `PUT /api/v1/notifications/preferences`.
- Push delivery via a Celery task (`apps/notification/tasks.py`) + in-app feed; an event subscriber (`apps/notification/subscribers.py`) arms notifications from domain events.

### Out of scope
- Scheduled reminder timers and project-specific routing rules (extend per project).

## Database tables (Django models — `apps/notification/models.py`)

- `Notification` — id, user (FK), type, title, body, data (JSONField), read_at, created_at.
- `NotificationPreference` — id, user (FK, unique), channels (JSONField), routing_rules (JSONField).

## Events

- Emitted: none.
- Consumed (Kafka subscriber): `user.registered` (welcome), `user.suspended`, `payment.*`, and other domain events as owning apps publish them.

## Acceptance criteria

- [ ] Endpoints work: feed (paginated), unread-count, read-all, `:id/read`, preferences GET/PUT.
- [ ] Push delivery runs as a Celery task; in-app feed persists; mark-read updates `read_at`.
- [ ] Per-user preferences + routing rules persisted; defaults applied when none set.
- [ ] The subscriber creates notifications from domain events idempotently (`processed_events`).
- [ ] Ownership enforced — a user only sees/marks their own notifications (404 otherwise).
- [ ] User-facing notification text localized via Django i18n.
- [ ] All ORM access in `repositories.py`; views thin; output via serializers/envelope.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Tasks (optional)

<!-- Leave for /parse-features to decompose. -->
