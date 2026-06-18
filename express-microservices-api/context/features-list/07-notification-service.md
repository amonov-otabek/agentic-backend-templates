# Feature 07 — Notification Service

- Feature ID: FEAT-07
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: FEAT-01, FEAT-02, FEAT-03

## Goal

Stand up `notification-service` as a fully standalone Express + TS microservice that owns
in-app + push notifications and per-user notification preferences. It owns its **own
Postgres database** (`notification_db`), its **own outbox** (`domain_events`) and
**`processed_events`**, and is reachable by clients **only through the gateway** under
`/api/v1/notifications/*`. It consumes identity and payment domain events to generate
notifications, and delivers them in-app plus over a real-time WebSocket channel.

## Scope

### Gateway-exposed endpoints (proxied by the gateway, notification.controller handles)

Clients call these on the gateway at `/api/v1/...`; the gateway routes the
`/notifications` prefix to this service. The service mounts the same paths **without**
the `/api/v1` prefix (the gateway owns the public prefix).

- `POST /api/v1/notifications` — create/dispatch a notification.
- `GET /api/v1/notifications` — paginated in-app feed (caller-scoped via `x-user-id`).
- `GET /api/v1/notifications/unread-count`.
- `PATCH /api/v1/notifications/read-all` · `PATCH /api/v1/notifications/:id/read`.
- `GET /api/v1/notifications/preferences` · `PUT /api/v1/notifications/preferences`.

### Real-time delivery

- WebSocket push (Socket.IO room per `userId` via `shared/providers/realtime.provider.ts`).
  If realtime is enabled, the gateway MUST support **WebSocket upgrade passthrough** to
  this service for the notifications realtime path — call this out in the gateway registry.
  The authenticated `userId` comes from the gateway's injected `x-user-id` on the upgrade.

### Internal (not gateway-exposed)

- `events/subscribers/notification.subscriber.ts` — Kafka consumer (distinct `groupId`)
  that consumes `user.events` (`UserSignedUp`→welcome, `PasswordChanged`→security,
  `RoleAssigned`→account) and `payment.events` (`PaymentConfirmed`, `PaymentRefunded`),
  and calls `notifyUser()`, which respects per-channel preferences and fans out (in-app
  persist + WebSocket push + email/SMS handed to the message-service via its events/queues).
  Deduped via `processed_events`.
- `AccountDeleted` (topic `user.events`) — purge this service's `user_id` notifications/preferences (GDPR).
- i18n template rendering via `shared/i18n` (generic locales).
- `shared/outbox/` — outbox + sweeper over this service's `domain_events` (present even though no events are published yet, for parity).
- `/health`, `/health/live`, `/health/ready` (probes notification_db + redis + kafka).
- Out of scope: project-specific notification types, reminder scheduling, and routing rules.

## Events published / consumed

- Published: none.
- Consumed:
  - `UserSignedUp`, `PasswordChanged`, `RoleAssigned`, `AccountDeleted` (topic `user.events`).
  - `PaymentConfirmed`, `PaymentRefunded` (topic `payment.events`).

## DB tables owned (database: `notification_db`)

- `notifications` — id (uuid PK), user_id (bare reference, no FK), type, title, body, data
  (jsonb), is_read, read_at, created_at, updated_at.
- `notification_preferences` — user_id (PK, bare reference), per-channel boolean opt-ins
  (email, sms, push, in_app), created_at, updated_at.
- `domain_events` — this service's transactional outbox.
- `processed_events` — consumer idempotency ledger (event id + consumer group).

## Acceptance criteria

- [ ] `notification-service` boots standalone, connects ONLY to `notification_db`, runs its own numbered forward-only migrations, and exposes `/health`, `/health/live`, `/health/ready`.
- [ ] Gateway routes `/api/v1/notifications/*` to this service; service mounts paths without the `/api/v1` prefix.
- [ ] Routes work: feed (paginated, caller-scoped), `unread-count`, `read-all`, `:id/read`, preferences GET/PUT.
- [ ] In-app feed delivers with real-time WebSocket push; mark-read updates `read_at`/`is_read`; unread-count is accurate.
- [ ] If realtime is used, the gateway performs WebSocket upgrade passthrough to this service and forwards the authenticated `x-user-id`.
- [ ] Per-user preferences (per-channel booleans email/sms/push/in_app) persist and gate delivery.
- [ ] `notification.subscriber` consumes identity (`user.events`) and payment (`payment.events`) events and fans out delivery (in-app + WebSocket + email/SMS via message-service); each subscriber uses a distinct Kafka `groupId` and dedupes via `processed_events`.
- [ ] Notification copy rendered through `shared/i18n`.
- [ ] All SQL in repositories (raw parameterized); responses use the shared-contracts envelope; errors i18n-localized by `ErrorCode`.
- [ ] No cross-service DB access, no cross-service code imports; only `packages/shared-contracts` is shared (envelope, ErrorCode, event payload schemas).
- [ ] Lint, typecheck, native build, and tests pass.

## Tasks

<!-- Left for /parse-features to decompose into per-task units. Cover: service
     bootstrap (server/configs/db/migrations/health), notifications CRUD + read
     state + unread-count, preferences GET/PUT, Socket.IO realtime provider +
     gateway WS passthrough, notification.subscriber consuming user.events +
     payment.events with idempotency, i18n rendering, and integration tests. -->
