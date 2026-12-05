# Feature 02 — Identity Module

- Feature ID: FEAT-02
- Status: todo
- Depends on: FEAT-01 (setup)
- App: `django-monolith-api`

> TO BUILD — empty project. This spec describes the planned `apps/identity`
> Django app. Every other domain module depends on it. All authentication is
> owned exclusively by this app — no other app performs auth checks.

## Goal

Implement the full authentication and identity layer as the `apps/identity`
Django app: registration/login (simplejwt), email/phone verification,
password reset/change, 2FA (TOTP), OAuth (social), sessions with refresh
rotation, devices, profile, RBAC, and admin user management. Emits identity
domain events through the outbox.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `register` (email/phone + password, Argon2) creates a `user`-role account and emits `user.registered` through the outbox.
- [ ] `login` issues an access + refresh JWT pair (simplejwt); a 2FA-enabled account gets a challenge instead of tokens.
- [ ] Bad credentials → 401 (`error.code` asserted, not message text); login/resend are throttled via DRF throttling (Redis store).
- [ ] Email verification (code + magic link) and phone verification (selectable provider channel) work; resend works; codes are single-use with Redis TTL.
- [ ] forgot → reset (token) → change (authenticated) flows work with Argon2; no plaintext stored; change-password revokes all other sessions.
- [ ] 2FA full cycle: setup → enable → login challenge verify → disable; status endpoint reflects state (`pyotp` TOTP).
- [ ] Refresh rotation: a new pair is issued and the old refresh is rejected immediately afterward.
- [ ] Sessions list/revoke/revoke-all; devices list/trust/remove; security summary endpoint.
- [ ] OAuth callback creates/links a user (gated by `OAUTH_CALLBACK_SECRET`); providers list + unlink work.
- [ ] `switch-role` sets the active role (held roles only); `admin`/`user` exclusivity enforced; protected routes check the active role.
- [ ] Profile GET/PATCH (display name, avatar, language); output shaped through serializers (no raw model rows leaked).
- [ ] Admin (admin role only): users list (search) / detail / toggle-active / roles assign-revoke / suspend (with reason) / reactivate / delete + roles list; suspended/deactivated users hidden from non-admin queries.
- [ ] All routes except register/login/verify*/forgot/reset/oauth-callback are JWT-protected by default (default-deny); public ones opt out with `AllowAny`.
- [ ] All ORM access lives in `repositories.py`; views stay thin; multi-write operations run in `transaction.atomic()`.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Contract

### Database tables (Django models — `apps/identity/models.py`)

ORM models (Django migrations, not raw SQL). Entity-prefixed fields map to
plain DB columns; UUID PKs; tz-aware timestamps; soft delete via `deleted_at`.

- `User` (custom user model) — id, email, phone, password (Argon2), display_name, avatar_url, language, status (active/suspended/deactivated), is_active, deleted_at, timestamps.
- `Role` — code (`user`/`admin`, extensible) + `Permission`; user↔role M2M assignment (Django groups/permissions or dedicated models).
- `Session` — id, user, refresh token (hashed), device, expires_at, revoked_at.
- `VerificationToken` — user, kind (email_code/email_link/phone_code/password_reset), token/code hash, expires_at, used_at (single-use).
- `Device` — id, user, push_token, platform, trusted, last_seen_at.
- `OAuthAccount` — id, user, provider, provider_user_id, email.
- `TwoFactor` — id, user, secret, enabled.
- `SecuritySettings` — id, user, two_fa_enabled, last_password_change, trusted_device_count, last_login_at.

Short-lived verification codes / resend rate counters may use Redis with TTL
rather than DB rows (5-min code TTL; 60-sec resend counter).

### Events

#### Emitted (via outbox → Kafka `user.events`)
- `user.registered` — { user_id, email, phone } — consumed by message (welcome email), notification, analytics.
- `user.role_assigned` — { user_id, role } — consumed by audit.
- `user.suspended` — { user_id, reason } — consumed by notification + audit.
- `user.reactivated` — { user_id } — consumed by audit.
- `user.logged_in` / `user.password_changed` — { user_id } — consumed by audit/security alerts.

#### Consumed
- None (identity is the source; other apps consume its events).

## Notes

### Scope (DRF endpoints — `apps/identity/urls.py`, included under `/api/v1`)

#### Registration & login (auth views)

- `POST /api/v1/auth/register` — register with email/phone + password (Argon2 hasher). Auto-assign the `user` role. Emits `user.registered`.
- `POST /api/v1/auth/login` — email/phone + password → JWT access + refresh pair (simplejwt). If 2FA is enabled, returns a 2FA challenge instead of tokens.
- `POST /api/v1/auth/verify-email` — verify email via a 6-digit code.
- `POST /api/v1/auth/verify-email-link` — verify email via magic-link token.
- `POST /api/v1/auth/verify-phone` — verify phone via a code delivered over a selectable channel (email/SMS provider abstraction; default per config).
- `POST /api/v1/auth/resend-verification` — resend the email/phone code.

#### Password (password views)

- `POST /api/v1/auth/forgot-password` — start reset (email/phone).
- `POST /api/v1/auth/reset-password` — complete reset with token + new password.
- `PATCH /api/v1/auth/password` — change password (authenticated; current + new). Revokes all other sessions.

#### Two-factor auth — `/api/v1/2fa` (TOTP via `pyotp`)

- `GET /2fa/status` · `POST /2fa/setup` (TOTP secret + provisioning QR) · `POST /2fa/enable` · `POST /2fa/verify` (login challenge → tokens) · `DELETE /2fa/disable`.

#### OAuth (social) — `/api/v1/oauth`

- `POST /oauth/callback` — provider profile → find/create user → tokens (gated by `OAUTH_CALLBACK_SECRET` header; unset = endpoint disabled).
- `GET /oauth/providers` — list linked providers · `DELETE /oauth/:provider` — unlink.

#### Sessions, refresh & devices

- `POST /api/v1/auth/refresh` — exchange a valid refresh token for a new JWT pair (rotation: old refresh invalidated immediately).
- `POST /api/v1/auth/logout` — invalidate the current session.
- `GET /api/v1/sessions` · `DELETE /api/v1/sessions` (revoke all) · `DELETE /api/v1/sessions/:id` (revoke one).
- `GET /api/v1/devices` · `PATCH /api/v1/devices/:id/trust` · `DELETE /api/v1/devices/:id`.
- `GET /api/v1/security` — security settings summary (2FA state, trusted devices, last login).

#### Profile — `/api/v1/profile`

- `GET /api/v1/profile/me` — current user profile.
- `PATCH /api/v1/profile/me` — update display name, avatar, language preference.

#### RBAC & role management

- `POST /api/v1/auth/switch-role` — set the active role for the current session (must be a role the user holds).
- Held roles come from the user↔role assignment (Django groups/permissions or dedicated `roles` models). `admin` is exclusive of `user`.
- Custom DRF permission classes in `apps/core/permissions.py` enforce the active role + `AllowAny` opt-outs.

#### Admin user management — `/api/v1/admin` (DRF admin viewsets, `admin` role only)

- `GET /admin/users` — paginated user list with search (phone, email, name).
- `GET /admin/users/:id` — user detail.
- `PATCH /admin/users/:id/toggle-active` — activate/deactivate.
- `PATCH /admin/users/:id/roles` — assign or revoke roles (bulk multi-role).
- `POST /admin/users/:id/suspend` — suspend with a mandatory reason. Emits `user.suspended`.
- `POST /admin/users/:id/reactivate` — reactivate a suspended user. Emits `user.reactivated`.
- `DELETE /admin/users/:id` — soft-delete user (30-day GDPR window).
- `GET /admin/roles` — list roles.

#### JWT session contract

- Access token: short-lived (`ACCESS_TOKEN_LIFETIME`, default 15m) signed with `JWT_SIGNING_KEY`. Payload carries `sub` (user id), `roles`, and the active `session_id`.
- Refresh token: long-lived (`REFRESH_TOKEN_LIFETIME`, default 7d), persisted in the `sessions` table, rotated on every use (old token blacklisted/invalidated).

#### Out of scope
- Payment, wallet, or balance logic (separate apps; identity only emits events).
- Cross-app reactions (welcome email, analytics) — those live in consuming apps' subscribers.

### Notes

#### Redis keys
- `verify:{channel}:{user_id}` → `{ code_hash, attempts }` with 5-min TTL.
- `verify:rate:{identifier}` → counter with 60-sec TTL (resend rate limiting).
- `session:{session_id}` → cached session data, TTL matching the access token.

#### Tasks (optional)

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
