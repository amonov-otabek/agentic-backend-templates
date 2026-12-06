# Feature 07 — Message Module

- Feature ID: FEAT-07
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastapi-monolith-api`

> TO BUILD on the FastAPI foundation. Owns outbound transactional email + SMS
> for non-auth flows, delivered asynchronously via a queue.

## Goal

Own outbound transactional messaging (email + SMS) for non-auth flows. Other
modules enqueue messages through this module's service; a queue worker delivers
each message via its channel provider and records delivery status. Subscribes to
`user.registered` to send the welcome email.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /messages` enqueues a message (row + queue job); `GET /messages` + `GET /messages/{id}` return status.
- [ ] The worker delivers email (SMTP) and SMS via their providers; success → `sent`, provider error → `failed` with the error recorded.
- [ ] `user.registered` triggers a welcome email through the subscriber (deduped).
- [ ] Message bodies are localized through `shared/i18n`; no secrets in code (providers configured from env).
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Contract

### Database tables (SQLAlchemy models — this module owns)

- `messages` — id, channel, recipient, template_key, lang, status, provider_ref, error, created_at

### Events consumed

`user.registered` — triggers the welcome email.

### Events emitted

None (terminal delivery; status tracked on the `messages` row).

## Notes

### Scope

#### Router — prefix `/api/v1/messages`

- `POST /messages` — queue a message for delivery (channel `email` | `sms`).
- `GET /messages` — list (paginated) · `GET /messages/{id}` — detail.

#### Channels & delivery

- **Email** via SMTP (`aiosmtplib`) — `shared/providers/email`.
- **SMS** via the SMS provider — `shared/providers/sms`.
- Delivery model: `queue_message(user_id, dto)` writes a `messages` row (status `queued`) and enqueues a per-channel job to RabbitMQ (`email.jobs` / `sms.jobs`); the worker calls the provider and updates status (`sent` / `failed`).
- A `send_welcome` helper used by the registered-user subscriber.
- Templates rendered through `shared/i18n`.

#### Subscriber

- `subscribers/message.subscriber` consumes `user.registered` → enqueues the welcome email (deduped via `processed_events`).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
