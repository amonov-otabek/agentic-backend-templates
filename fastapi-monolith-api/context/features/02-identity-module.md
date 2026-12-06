# Feature 02 — Identity Module

- Feature ID: FEAT-02
- Status: todo
- Depends on: FEAT-01 (setup)
- App: `fastapi-monolith-api`

> This module is TO BUILD on the FastAPI foundation. It owns ALL authentication
> and identity — no other module performs auth checks. Routers stay thin, services
> hold logic, repositories own DB access (async SQLAlchemy), Pydantic schemas
> validate I/O, and DI flows through `Depends`.

## Goal

Implement the full authentication and identity layer: registration, login,
email/phone verification, password reset/change, TOTP 2FA, OAuth, JWT sessions
with refresh rotation, device management, profiles, admin user management, and
RBAC. Every other module depends on this for identity.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `register` (email/phone + password, bcrypt) creates a `user` and emits `user.registered`.
- [ ] `login` issues an access + refresh JWT pair; when 2FA is enabled, returns a 2FA challenge instead.
- [ ] Bad credentials → 401; register/login/resend are rate-limited via the rate-limit dependency.
- [ ] Email verification (code + magic link) and phone verification (selectable channel) work; resend works; codes are single-use with Redis TTL.
- [ ] forgot / reset / change-password flows work; bcrypt hashing; no plaintext; change-password revokes other sessions.
- [ ] 2FA setup → enable → sign-in challenge verify → disable (TOTP via `pyotp`) full cycle.
- [ ] Refresh rotation: a new pair is issued and the old refresh token is rejected immediately after.
- [ ] Sessions list/revoke/revoke-all + devices list/trust/remove + security summary.
- [ ] OAuth callback (guarded by `OAUTH_CALLBACK_SECRET`) creates/links a user; providers list + unlink.
- [ ] Role switch sets the active role (held roles only); `admin`/`user` exclusivity enforced; protected routes check the active role via `require_permission`.
- [ ] Profile GET/PATCH + avatar upload (storage provider) + addresses CRUD (max 5, default invariant, ownership).
- [ ] Admin: users list/get/toggle-active/roles assign-revoke/suspend (with reason)/reactivate/delete + roles list (admin only); suspended/deactivated/soft-deleted users hidden from non-admin queries.
- [ ] All routes except register/login/verify*/forgot/reset/oauth-callback are protected by the `get_current_user` dependency.
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Contract

### Database tables (SQLAlchemy models — this module owns)

- `users` — id, phone, email, password_hash (bcrypt), display_name, avatar_url, language, status, deleted_at, timestamps
- `roles` — id, code, name · `user_roles` — user_id, role_id (assignment)
- `permissions` — id, code · `role_permissions` — role_id, permission_id
- `sessions` — id, user_id, refresh_token_hash, device_id, expires_at, created_at
- `tokens` — id, user_id, kind (email_code/magic_link/phone_code/password_reset), token_hash, expires_at
- `devices` — id, user_id, push_token, platform, trusted, last_seen_at
- `oauth_accounts` — id, user_id, provider, provider_user_id, email
- `twofa` — id, user_id, secret, enabled
- `security_settings` — id, user_id, two_fa_enabled, last_password_change, trusted_device_count, last_login_at
- `avatars` — id, user_id, url, storage_key
- `user_addresses` — id, user_id, label, address_line, notes, is_default, created_at (max 5/user enforced in service)

### Redis keys

- `verify:{channel}:{user_id}` → `{ code_hash, attempts }` with 5-min TTL (email/phone codes)
- `verify:rate:{identifier}` → counter with 60-sec TTL (resend rate limiting)
- `session:{session_id}` → cached session data, TTL matching the access token

### Events emitted

- `user.registered` — `{ user_id, email, phone }` — consumed by message (welcome email) + notification
- `user.logged_in` — `{ user_id, session_id }`
- `user.logged_out` — `{ user_id, session_id }`
- `user.password_changed` — `{ user_id }`
- `user.role_assigned` — `{ user_id, role }` — consumed by audit
- `user.suspended` — `{ user_id, reason }` — consumed by notification + audit
- `user.reactivated` — `{ user_id }` — consumed by audit

## Notes

### Scope

#### Email / Phone Auth — router prefix `/api/v1/auth`

- `POST /auth/register` — register with email/phone + password (passlib bcrypt). Creates a `user` with the `user` role. Emits `user.registered`.
- `POST /auth/login` — email/phone + password → JWT access + refresh pair. If 2FA is enabled, returns a 2FA challenge instead of tokens.
- `POST /auth/verify-email` — verify email via 6-digit code.
- `POST /auth/verify-email-link` — verify email via magic-link token.
- `POST /auth/verify-phone` — verify phone via a code delivered over a selectable channel (SMS default). The request carries the chosen channel; the service routes delivery via the message/SMS provider.
- `POST /auth/resend-verification` — resend the email/phone code (rate-limited).

#### Password — router prefix `/api/v1/auth`

- `POST /auth/forgot-password` — start reset (email/phone).
- `POST /auth/reset-password` — complete reset with token + new password.
- `PATCH /auth/password` — change password (authenticated; current + new). Revokes other sessions.

#### Two-Factor Auth — router prefix `/api/v1/2fa`

- `GET /2fa/status` · `POST /2fa/setup` (TOTP secret + QR via `pyotp`) · `POST /2fa/enable` · `POST /2fa/verify` (sign-in challenge → tokens) · `DELETE /2fa/disable`.

#### OAuth — router prefix `/api/v1/oauth`

- `POST /oauth/callback` — provider profile → find/create user → tokens (guarded by `OAUTH_CALLBACK_SECRET` header; unset = endpoint disabled).
- `GET /oauth/providers` — list linked providers · `DELETE /oauth/{provider}` — unlink.

#### Sessions & Devices

- `POST /api/v1/auth/refresh` — exchange a valid refresh token for a new JWT pair (rotation).
- `POST /api/v1/auth/logout` — invalidate the current session.
- `GET /api/v1/sessions` · `DELETE /api/v1/sessions` (revoke all) · `DELETE /api/v1/sessions/{id}` (revoke one).
- `GET /api/v1/devices` · `PATCH /api/v1/devices/{id}/trust` · `DELETE /api/v1/devices/{id}`.
- `GET /api/v1/security` — security settings summary (2FA state, trusted devices, last login).

#### JWT sessions

- Access token: short-lived JWT signed with `JWT_ACCESS_SECRET` (TTL `JWT_ACCESS_TTL`, default 900s). Payload: `{ sub: user_id, roles: list[str], session_id }`.
- Refresh token: long-lived, signed with `JWT_REFRESH_SECRET` (TTL `JWT_REFRESH_TTL`, default 604800s), stored in `sessions`, **rotated on every use** (old token invalidated immediately).
- A `get_current_user` dependency verifies the token; `require_permission(...)` enforces roles/permissions.

#### Role management (RBAC)

- `POST /api/v1/auth/switch-role` — set the active role for the current session (must be a role the user holds).
- Held roles come from the user↔role assignment. `admin` cannot be combined with `user`.
- Generic roles: `user` (standard) and `admin` (elevated); roles/permissions tables drive the permission dependency and are extensible per project.

#### Profile — router prefix `/api/v1/profile`

- `GET /profile/me` — current user profile · `PATCH /profile/me` — update display name, avatar, language preference.
- `POST /profile/avatar` — upload avatar via the storage provider.
- `POST /profile/addresses` (max 5/user) · `GET /profile/addresses` · `DELETE /profile/addresses/{id}`.

#### Admin — router prefix `/api/v1/admin` (admin role only)

- `GET /admin/users` — paginated user list with search (email, phone, name).
- `GET /admin/users/{id}` — user detail.
- `PATCH /admin/users/{id}/toggle-active` — activate/deactivate.
- `PATCH /admin/users/{id}/roles` — assign or revoke roles (bulk multi-role).
- `POST /admin/users/{id}/suspend` — suspend with a mandatory reason.
- `POST /admin/users/{id}/reactivate` — reactivate a suspended user.
- `DELETE /admin/users/{id}` — soft-delete user.
- `GET /admin/roles` — list roles.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
