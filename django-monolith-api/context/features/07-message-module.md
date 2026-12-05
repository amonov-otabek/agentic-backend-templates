# Feature 07 — Message Module

- Feature ID: FEAT-07
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `django-monolith-api`

> TO BUILD — empty project. This spec describes the planned `apps/message`
> Django app. Async transactional messaging (email + SMS) via Celery.

## Goal

Own outbound transactional messaging across email and SMS for non-auth
flows. Other apps queue messages through this app's service interface;
delivery runs asynchronously on Celery workers via pluggable providers. A
`user.registered` subscriber sends the welcome email.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /messages` queues a message; `GET /messages` + `GET /messages/:id` return status; delivery runs via Celery worker tasks.
- [ ] Email (SMTP) and SMS channels deliver through the provider abstraction.
- [ ] `user.registered` → welcome email subscriber fires (idempotent via `processed_events`); worker + subscriber start at boot, disabled under test settings.
- [ ] Failed sends are recorded (status=`failed`) with the provider error; no secrets in code (env only).
- [ ] Template rendering localized via Django i18n.
- [ ] All ORM access in `repositories.py`; views thin; output via serializers/envelope.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Contract

### Database tables (Django models — `apps/message/models.py`)

- `Message` — id, channel, to, template_key, lang, status (queued/sent/failed), provider_ref, error, created_at.

### Events

- Emitted: none.
- Consumed (Kafka subscriber): `user.registered` → welcome email; also callable directly by other apps via the service interface.

## Notes

### Scope (DRF endpoints — `apps/message/urls.py`)

- `POST /api/v1/messages` — queue a message for delivery (channel `email` | `sms`).
- `GET /api/v1/messages` — list (paginated) · `GET /api/v1/messages/:id` — detail.

#### Channels & delivery
- **Email** via `django.core.mail` (SMTP) and **SMS** via a generic SMS provider, behind a provider abstraction.
- Delivery model: a service `queue_message(user_id, payload)` enqueues per-channel Celery tasks (`deliver_email`, `deliver_sms`); failures are terminal (status=`failed`); a `send_welcome` helper exists.
- `user.registered` subscriber (`apps/message/subscribers.py`) → welcome email; subscriber + worker start at boot (off under test settings).
- Template rendering localized via Django i18n.

#### Out of scope
- Auth verification codes (identity owns its own delivery path for phone/email verification).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
