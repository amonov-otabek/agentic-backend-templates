# Feature 02 — Identity Module

- Feature ID: FEAT-02
- Status: todo
- Depends on: FEAT-01 (setup)
- App: `express-monolith-api`

> Reference implementation (not shipped — this template contains docs only, so every
> capability starts unbuilt): **implemented + tested** (`src/modules/identity-module/`).
> Auth, profile, sessions, devices, 2FA, OAuth, security, admin, and password
> flows ship working. This spec documents the surface so a derived project can
> retarget roles/branding and extend it. All auth is owned exclusively by the
> identity module — no other module performs auth checks.

## Goal

Implement the full authentication and identity layer: sign-up / sign-in /
refresh / logout, email + phone verification, password reset/change, 2FA (TOTP),
OAuth, sessions, devices, security summary, profile, and admin user management
with RBAC. Every other module depends on this for identity and authorization.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `sign-up` (email/phone + password, `bcryptjs`) creates a `user` and emits `UserSignedUp`.
- [ ] `sign-in` issues an access + refresh JWT pair; when 2FA is enabled, returns a 2FA challenge instead.
- [ ] Bad credentials → 401; sign-in / resend are rate-limited.
- [ ] Email verification (code + magic link) and phone verification work; resend works.
- [ ] forgot / reset / change password flows work; `bcryptjs` hashing; no plaintext stored.
- [ ] 2FA setup → enable → sign-in challenge verify → disable (TOTP) full cycle.
- [ ] Refresh rotation: a new pair is issued and the old refresh is rejected immediately after.
- [ ] Sessions list/revoke/revoke-all; devices list/trust/remove; security summary.
- [ ] OAuth callback creates/links a user (gated by `OAUTH_CALLBACK_SECRET`); providers list + unlink.
- [ ] Profile GET/PATCH (`/profile/me`), public `/profile/:id`, avatar upload (Cloudinary).
- [ ] Admin: users list (search) / get / toggle-active / role / delete + roles list (`admin` only);
      deactivated/soft-deleted users hidden from non-admin queries.
- [ ] All routes except sign-up/sign-in/verify*/forgot/reset/oauth-callback/telegram-webhook
      are JWT-protected (apply `auth` middleware explicitly).
- [ ] Errors are i18n-localized by `ErrorCode`; tests assert on `error.code`, not message text.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables

Template-provided (owned by this module):

- `users` — id, email, phone, password_hash (`bcryptjs`), display_name, status, language, timestamps, `deleted_at`
- `roles` · `permissions` · `role_permissions` — RBAC
- `sessions` — id, user_id, refresh token, device_id, expires_at
- `verification_tokens` — email code + magic link + phone code
- `devices` — id, user_id, platform, trusted, last_seen_at
- `oauth_accounts` — id, user_id, provider, provider_user_id, email
- `two_factor_auth` — id, user_id, secret, enabled
- `security_settings` — id, user_id, two_fa_enabled, last_password_change, last_login_at, …
- `avatars` — id, user_id, url, storage_key

### Events emitted / consumed

- Emitted (topic `user.events`): `UserSignedUp` · `UserLoggedIn` · `UserLoggedOut` ·
  `LoginRateLimited` · `PasswordChanged` · `RoleAssigned` (plus role lifecycle:
  `RolePromoted` / `RoleRevoked`, account lifecycle events).
- Consumed: none directly — identity is upstream. `UserSignedUp` is consumed by
  message (welcome email) and audit.
- All writes go through the transactional outbox (`domain_events`); the sweeper
  publishes to Kafka so events commit atomically with state.

## Notes

### Scope

#### Auth — `/api/v1/auth` (auth.controller)

- `POST /api/v1/auth/sign-up` — register with email/phone + password (`bcryptjs`).
  Auto-assigns the `user` role. Emits `UserSignedUp`.
- `POST /api/v1/auth/sign-in` — email/phone + password → JWT access + refresh
  pair. If 2FA is enabled, returns a 2FA challenge instead of tokens. Emits
  `UserLoggedIn` (and `LoginRateLimited` when throttled).
- `POST /api/v1/auth/refresh` — exchange a valid refresh token for a new JWT pair
  (rotation: old refresh invalidated).
- `POST /api/v1/auth/logout` — invalidate the current session. Emits `UserLoggedOut`.
- `POST /api/v1/auth/verify-email` — verify email via 6-digit code.
- `POST /api/v1/auth/verify-email-link` — verify email via magic-link token.
- `POST /api/v1/auth/verify-phone` — verify phone via a delivered code (channel
  provider abstracted via `shared/providers` — Telegram / SMS via Twilio).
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

- `POST /oauth/callback` — provider profile → find/create user → tokens
  (gated by `OAUTH_CALLBACK_SECRET` via the `x-oauth-secret` header; unset = disabled).
- `GET /oauth/providers` — list linked providers · `DELETE /oauth/:provider` — unlink.

#### Sessions & Devices & Security

- `GET /api/v1/sessions` · `DELETE /api/v1/sessions` (revoke all) ·
  `DELETE /api/v1/sessions/:id` (revoke one).
- `GET /api/v1/devices` · `PATCH /api/v1/devices/:id/trust` · `DELETE /api/v1/devices/:id`.
- `GET /api/v1/security` — security settings summary (2FA state, trusted devices, last login).

#### JWT sessions

- Access token: short-lived JWT (`JWT_EXPIRES_TTL`, default 900s / 15m). Payload
  carries `sub` (userId), roles, and the session id.
- Refresh token: long-lived (`JWT_REFRESH_EXPIRES_TTL`, default 604800s / 7d),
  stored in `sessions`, rotated on every use (old token invalidated). Cookie
  signed with `SESSION_TOKEN_SECRET`.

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

#### RBAC

- `roles` / `permissions` / `role_permissions` tables drive the `permission`
  middleware. Default roles: `user`, `admin`. Routes are public unless they chain
  the `auth` (+ `permission`) middleware before the controller.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
