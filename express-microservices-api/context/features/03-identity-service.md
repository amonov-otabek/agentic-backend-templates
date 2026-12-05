# Feature 03 — Identity Service

- Feature ID: FEAT-03
- Status: todo
- Depends on: FEAT-01, FEAT-02
- App: `express-microservices-api`

> Identity is a **standalone Express service** (`services/identity-service/`, DB
> `identity_db`, workspace package `@app/identity-service`) carved out of the
> monolith identity module. It owns the entire authn/authz surface and is the
> system's **JWT authority** — it mints the access + refresh tokens that the
> **gateway** verifies. No other service performs auth checks; they trust the
> `x-user-id` / `x-roles` headers the gateway injects after verifying an
> identity-minted token. All endpoints are reached by clients **through the
> gateway** under `/api/v1/*`; identity is never exposed publicly (boundary
> rule 4). It is an **event producer** (publishes via its own outbox) and
> consumes no cross-service events.

## Goal

Stand up identity as its own deployable service with its own Postgres database,
serving the full identity surface (auth, password, email/phone verification, 2FA
TOTP, OAuth, sessions, devices, security, profile, admin user management, RBAC)
behind the gateway, minting the JWTs the gateway verifies, and publishing identity
domain events through a per-service transactional outbox. Every other service
depends on this one as the source of truth for users and roles.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `services/identity-service/` is a standalone Express app (own `server.ts`,
      `configs/`, `database/`, `events/`, `shared/`) wired to its own `identity_db`;
      it connects to no other service's database (boundary rule 1).
- [ ] `sign-up` (email/phone + password, `bcryptjs`) creates a `user`, auto-assigns
      `user`, and emits `UserSignedUp` via the outbox.
- [ ] `sign-in` mints an access + refresh JWT pair signed with the gateway-shared
      secret; when 2FA is enabled it returns a 2FA challenge instead of tokens.
- [ ] Bad credentials → 401; sign-in / resend are rate-limited and emit `LoginRateLimited`.
- [ ] Email verification (code + magic link) and phone verification work; resend works.
- [ ] forgot / reset / change password flows work (`bcryptjs`, no plaintext stored);
      change emits `PasswordChanged`.
- [ ] 2FA setup → enable → sign-in challenge verify → disable (TOTP) full cycle.
- [ ] Refresh rotation: a new pair is issued and the old refresh is rejected
      immediately after; refresh state lives in this service's `sessions`.
- [ ] Sessions list/revoke/revoke-all; devices list/trust/remove; security summary.
- [ ] OAuth callback creates/links a user and mints tokens (gated by
      `OAUTH_CALLBACK_SECRET`); providers list + unlink.
- [ ] Profile GET/PATCH (`/profile/me`), public `/profile/:id`, avatar upload (Cloudinary).
- [ ] Admin: users list (search) / get / toggle-active / role / delete + roles list
      (`admin` only); deactivated/soft-deleted users hidden from non-admin queries.
- [ ] RBAC tables (`roles`, `permissions`, `role_permissions`) drive the `permission`
      middleware; admin routes re-check the gateway-forwarded `x-roles`.
- [ ] Identity reads `x-user-id` / `x-roles` from the gateway via the identity-header
      middleware and strips any client-supplied identity headers; it does **not**
      re-verify the raw JWT, but re-checks critical permissions (api-context auth model).
- [ ] All routes except sign-up / sign-in / refresh / verify* / forgot / reset /
      oauth-callback / telegram-webhook are protected (auth middleware applied explicitly).
- [ ] Every response uses the shared-contracts envelope; the gateway forwards both
      success and error envelopes through unchanged (no re-wrapping).
- [ ] Per-service migrations are numbered, forward-only, idempotent (`uuid_generate_v4()`
      PKs, `TIMESTAMPTZ`, soft delete via `deleted_at`); `db:migrate` builds `identity_db`
      including `domain_events` + `processed_events`.
- [ ] Outbox + idempotency: publishers write `domain_events` inside the state-change
      transaction and the sweeper publishes to Kafka; trace-id propagates request → event.
- [ ] `/health`, `/health/live`, `/health/ready` (probes Postgres/Redis/Kafka) exist;
      the gateway aggregate includes identity.
- [ ] Errors are i18n-localized by `ErrorCode` (keys from shared-contracts); tests
      assert on `error.code`, not message text.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (owned by identity_db)

Identity owns its **own** Postgres database. No other service may query these
tables; other services hold a bare `user_id` reference only (boundary rules 1–2).

Domain tables (from the monolith identity migrations):

- `users` — id, email, phone, password_hash (`bcryptjs`), display_name, status, language, timestamps, `deleted_at`
- `roles` · `permissions` · `role_permissions` — RBAC
- `sessions` — id, user_id, refresh token, device_id, expires_at
- `verification_tokens` — email code + magic link + phone code
- `devices` — id, user_id, platform, trusted, last_seen_at
- `oauth_accounts` — id, user_id, provider, provider_user_id, email
- `two_factor_auth` — id, user_id, secret, enabled
- `security_settings` — id, user_id, two_fa_enabled, last_password_change, last_login_at, …
- `avatars` — id, user_id, url, storage_key

Infrastructure tables (per-service, this DB):

- `domain_events` — transactional outbox; identity publishers write events here in
  the caller's transaction, the sweeper publishes them to Kafka.
- `processed_events` — consumer idempotency ledger (present for parity; identity
  consumes no cross-service events today).
- `migrations` — applied-migration ledger (numbered, forward-only, idempotent).

### Events emitted / consumed

- **Emitted** (topic `user.events`, PascalCase, via the outbox): `UserSignedUp`,
  `UserLoggedIn`, `UserLoggedOut`, `LoginRateLimited`, `PasswordChanged`,
  `RoleAssigned`, plus role lifecycle (`RolePromoted`, `RoleRevoked`) and account
  lifecycle (`StaffAccountCreated`, `InitialPasswordSet`, `AccountClosureRequested`,
  `AccountClosureCancelled`, `AccountDeleted`) per the shared-contracts event catalog.
- **Consumed**: none cross-service — identity is the upstream producer.
- Payload schemas are defined once in `packages/shared-contracts/events/` and
  imported by publisher and consumers; all writes go through this service's
  transactional outbox (`domain_events`) so events commit atomically with state,
  and the sweeper publishes to Kafka.

## Notes

### Scope

All paths below are the **public gateway paths** (`/api/v1/*`); inside the service
the routers mount **without** the `/api/v1` prefix (the gateway owns it). The
gateway routes the `/auth`, `/password` (under `/auth`), `/2fa`, `/oauth`,
`/sessions`, `/devices`, `/security`, `/profile`, and `/admin` prefixes to
identity-service per the service registry.

#### Auth — `/api/v1/auth` (auth.controller)

- `POST /api/v1/auth/sign-up` — register with email/phone + password (`bcryptjs`).
  Auto-assigns the `user` role. Emits `UserSignedUp`.
- `POST /api/v1/auth/sign-in` — email/phone + password → JWT access + refresh
  pair (minted here). If 2FA is enabled, returns a 2FA challenge instead of
  tokens. Emits `UserLoggedIn`; emits `LoginRateLimited` when throttled.
- `POST /api/v1/auth/refresh` — exchange a valid refresh token for a new JWT pair
  (rotation: old refresh invalidated).
- `POST /api/v1/auth/logout` — invalidate the current session. Emits `UserLoggedOut`.
- `POST /api/v1/auth/verify-email` — verify email via 6-digit code.
- `POST /api/v1/auth/verify-email-link` — verify email via magic-link token.
- `POST /api/v1/auth/verify-phone` — verify phone via a delivered code (channel
  provider abstracted via `shared/providers` — SMS via Twilio / Telegram).
- `POST /api/v1/auth/resend-verification` — resend the email/phone code.
- `POST /api/v1/auth/telegram/webhook` — Telegram bot updates (secret-token header verified).
- `GET /api/v1/auth/telegram/link` — deep-link to bind a Telegram chat to the account.

#### Password — `/api/v1/auth` (password.controller)

- `POST /api/v1/auth/forgot-password` — start reset (email/phone).
- `POST /api/v1/auth/reset-password` — complete reset with token + new password.
- `PATCH /api/v1/auth/password` — change password (authenticated; current + new).
  Emits `PasswordChanged`.

#### Two-Factor Auth — `/api/v1/2fa` (twofa.controller)

- `GET /2fa/status` · `POST /2fa/setup` (TOTP secret + QR via `otplib`) ·
  `POST /2fa/enable` · `POST /2fa/verify` (sign-in challenge → tokens) ·
  `DELETE /2fa/disable`.

#### OAuth — `/api/v1/oauth` (oauth.controller)

- `POST /oauth/callback` — provider profile → find/create user → tokens minted
  here (gated by `OAUTH_CALLBACK_SECRET` via the `x-oauth-secret` header; unset = disabled).
- `GET /oauth/providers` — list linked providers · `DELETE /oauth/:provider` — unlink.

#### Sessions & Devices & Security

- `GET /api/v1/sessions` · `DELETE /api/v1/sessions` (revoke all) ·
  `DELETE /api/v1/sessions/:id` (revoke one).
- `GET /api/v1/devices` · `PATCH /api/v1/devices/:id/trust` · `DELETE /api/v1/devices/:id`.
- `GET /api/v1/security` — security settings summary (2FA state, trusted devices, last login).

#### Profile — `/api/v1/profile` (profile.controller)

- `GET /api/v1/profile/me` — current user profile.
- `PATCH /api/v1/profile/me` — update display name, language preference, etc.
- `POST /api/v1/profile/avatar` — avatar upload (Cloudinary via `shared/providers`).
- `GET /api/v1/profile/:id` — public profile.

#### Admin — `/api/v1/admin` (admin.controller, `admin` role)

- `GET /admin/users` — paginated user list with search (email, phone, name).
- `GET /admin/users/:id` — user detail.
- `PATCH /admin/users/:id/toggle-active` — activate/deactivate.
- `PATCH /admin/users/:id/role` — assign role. Emits `RoleAssigned`.
- `DELETE /admin/users/:id` — delete (soft) user.
- `GET /admin/roles` — list roles.

#### JWT authority (this service mints; the gateway verifies)

- **Access token**: short-lived JWT (`JWT_EXPIRES_TTL`, default 900s / 15m).
  Payload carries `sub` (userId), roles, and the session id.
- **Refresh token**: long-lived (`JWT_REFRESH_EXPIRES_TTL`, default 604800s / 7d),
  stored in this service's `sessions` table, rotated on every use (old token
  invalidated). Cookie signed with `SESSION_TOKEN_SECRET`.
- The gateway and identity **share the JWT verification secret** (or identity
  exposes JWKS); enforced by the env schema, secrets ≥ 32 chars. The gateway
  verifies once per request and injects `x-user-id` / `x-roles` to downstream
  services. Identity remains the source of truth for users and roles.

#### RBAC

- `roles` / `permissions` / `role_permissions` tables (in `identity_db`) drive the
  `permission` middleware. Default roles: `user`, `admin`. Routes are public unless
  they chain the identity-header `auth` (+ `permission`) middleware before the
  controller; protected admin routes re-check the forwarded roles (boundary rule 4).

#### Out of scope

- The gateway's JWT verification + header-injection logic and the service registry
  entry (owned by FEAT-01 / FEAT-02 gateway work — identity only mints tokens and
  exposes the shared secret/JWKS contract).
- Cross-service reactions to identity events (welcome email, signup metric, audit) —
  those live in the consuming services (message, analytic, audit, notification).
- Any synchronous service-to-service call (events-first; boundary rule 3).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
