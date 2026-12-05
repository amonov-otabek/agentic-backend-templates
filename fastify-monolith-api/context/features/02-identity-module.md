# Feature 02 — Identity Module

- Feature ID: FEAT-02
- Status: todo
- Depends on: FEAT-01 (setup)
- App: `fastify-monolith-api`

> Source of truth for this feature. Build it with "build FEAT-02"; `/review 02` records what works.

## Goal

Implement the full authentication and identity layer for the API. Every other
module depends on this. **All auth is owned exclusively by the identity module** —
no other module performs auth checks; they consume identity's domain events or the
shared `authenticate` / permission hooks.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `sign-up` (email/phone + password, bcryptjs) creates a `user` and emits `UserSignedUp`.
- [ ] `sign-in` issues an access + refresh JWT pair and emits `UserLoggedIn`; when 2FA is enabled it returns a `pending_token` challenge instead.
- [ ] Bad credentials → 401 (`error.code`, not message text); sign-in / resend rate-limited via `@fastify/rate-limit`.
- [ ] Email verification (code + magic link) and phone verification (Telegram + SMS) work; resend works; codes are single-use with a Redis TTL and deleted after success.
- [ ] forgot / reset / change-password flows work; bcryptjs hashing; no plaintext; change-password emits `PasswordChanged` and revokes other sessions (old refresh → 401).
- [ ] 2FA: `/2fa/verify` issues tokens from a `pending_token`; `/2fa/setup` → `/2fa/enable` → `/2fa/disable` cycle and `/2fa/status` all backed by `otplib`.
- [ ] Refresh rotation: a new pair is issued and the old refresh token is rejected immediately after.
- [ ] Sessions list / revoke / revoke-all; devices list / trust / remove; security summary.
- [ ] Google OAuth callback creates or links a user (gated by `OAUTH_CALLBACK_SECRET`); provider list + unlink.
- [ ] Profile GET/PATCH (incl. language preference) + avatar upload to Cloudinary.
- [ ] Admin users list (search) / get / toggle-active / assign-role / delete + roles list — `admin` only; soft-deleted / deactivated users hidden from non-admin queries.
- [ ] All routes except sign-up / sign-in / verify* / forgot / reset / oauth callback / telegram webhook are JWT-protected by the `authenticate` hook.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables

Migrations `001`–`011` (owned by this module):

- `roles` — role definitions; `role_permissions` joins to `permissions`.
- `permissions` — `resource:action` slugs.
- `users` — id, phone, email, password_hash (bcrypt), display_name, language, status, `deleted_at`, timestamps.
- `avatars` — id, user_id, url, storage_key.
- `sessions` — id, user_id, refresh token, device_id, expires_at.
- `devices` — id, user_id, fcm_token, platform, trusted, last_seen_at.
- `verification_tokens` — email code + magic-link + phone code (single-use, TTL).
- `oauth_accounts` — id, user_id, provider, provider_user_id, email.
- `two_factor_auth` — id, user_id, secret, enabled.
- `security_settings` — id, user_id, two_fa_enabled, last_password_change, trusted_device_count, last_login_at.

### Redis keys

- `verify:{channel}:{userId}` → `{ code_hash, attempts }`, 5-min TTL (email/phone codes).
- `verify:rate:{identifier}` → counter, 60-sec TTL (resend rate limiting).
- `session:{sessionId}` → cached session data, TTL matching the access token.

### Events emitted

PascalCase names, published via `user.publisher.ts` to the `user.events` topic.
`UserSignedUp` goes through the transactional outbox (publisher takes a `PoolClient`,
writes into `domain_events` in the sign-up tx); the rest publish directly via
`eventService.publish(...)`.

Actually emitted by the identity services today:

- `UserSignedUp` — emitted on sign-up; consumed by message (welcome email) + analytics. (Outbox-routed.)
- `UserLoggedIn` — emitted on sign-in; consumed by analytics.
- `UserLoggedOut` — emitted on logout.
- `PasswordChanged` — emitted on change-password; consumed by analytics.
- `RoleAssigned` — emitted by the admin assign-role flow.

`user.publisher.ts` also defines payloads/methods for `LoginRateLimited`,
`RolePromoted`, `RoleRevoked`, `StaffAccountCreated`, `InitialPasswordSet`,
`AccountClosureRequested`, `AccountClosureCancelled`, and `AccountDeleted`, but no
identity service calls them yet — they are publisher build-out, not emitted events.

### Events consumed

None (identity is the producer; downstream modules subscribe). Audit logging from
identity happens via direct synchronous `auditService.log()` calls, not via events.

## Notes

### Scope

All routes mount under `/api/v1`. The module aggregator (`identity.module.ts`)
registers each route plugin with a self-prefix.

#### Email / phone auth — `/auth` (`auth.routes.ts`)

- `POST /auth/sign-up` — register with email/phone + password (bcryptjs). Auto-assign the `user` role. Emits `UserSignedUp` (via the transactional outbox).
- `POST /auth/sign-in` — email/phone + password → JWT access + refresh pair. If 2FA is enabled, returns a 2FA challenge (`pending_token`) instead of tokens. Emits `UserLoggedIn` on success. (There is no `login_failed` event; bad creds just 401.)
- `POST /auth/verify-email` — verify email via 6-digit code. (No event emitted.)
- `POST /auth/verify-email-link` — verify email via magic-link token.
- `POST /auth/verify-phone` — verify phone via a code delivered over Telegram bot / SMS (Twilio). (No event emitted.)
- `POST /auth/resend-verification` — resend the email/phone code (rate-limited).
- `POST /auth/refresh` — exchange a valid refresh token for a new JWT pair (rotation).
- `POST /auth/logout` — invalidate the current session. Emits `UserLoggedOut`.
- `POST /auth/telegram/webhook` — Telegram bot updates (secret-token header verified).
- `GET /auth/telegram/link` — deep-link to bind a Telegram chat to the account.

#### Password — `/auth` (`password.routes.ts`)

- `POST /auth/forgot-password` — start reset (email/phone).
- `POST /auth/reset-password` — complete reset with token + new password. (No event emitted.)
- `PATCH /auth/password` — change password (authenticated; current + new). Emits `PasswordChanged`; revokes other sessions.

#### Two-factor auth — `/2fa` (`twofa.routes.ts`)

- `POST /2fa/verify` — public; verify the TOTP challenge during sign-in (consumes the `pending_token`) and issue tokens.
- `GET /2fa/status` — authenticated; current 2FA enabled state.
- `POST /2fa/setup` — authenticated; provision a TOTP secret + QR code.
- `POST /2fa/enable` — authenticated; confirm the first code, enable 2FA, return backup codes.
- `DELETE /2fa/disable` — authenticated; disable 2FA.
- All backed by `otplib`; `two_factor_auth` table + `twofa.service.ts`.

#### OAuth — `/oauth` (`oauth.routes.ts`)

- `POST /oauth/callback` — Google profile → find/create user → tokens (gated by `OAUTH_CALLBACK_SECRET` via the `x-oauth-secret` header; unset = endpoint disabled).
- Linked-provider list + unlink (built on the `oauth_accounts` table).

#### Sessions & devices — `/sessions`, `/devices`, `/security`

- `GET /sessions` · `DELETE /sessions` (revoke all) · `DELETE /sessions/:id` (revoke one).
- `GET /devices` · `PATCH /devices/:id/trust` · `DELETE /devices/:id`.
- `GET /security` — security settings summary (2FA state, trusted-device count, last login/password change).

#### JWT sessions

- Access token: JWT signed with `JWT_SECRET`, TTL `JWT_EXPIRES_TTL` (900s / 15m). Payload carries `{ sub: userId, roles, sessionId }`.
- Refresh token: signed with `JWT_REFRESH_SECRET`, TTL `JWT_REFRESH_EXPIRES_TTL` (604800s / 7d), stored in `sessions`, rotated on every use (old token invalidated). Cookie signed with `SESSION_TOKEN_SECRET`.

#### Profile — `/profile` (`profile.routes.ts`)

- `GET /profile/me` — current user profile.
- `PATCH /profile/me` — update display name, language preference, etc.
- `POST /profile/avatar` — upload avatar to Cloudinary (`avatars` table).
- `GET /profile/:id` — fetch another user's profile by id (requires `users:read` permission).

#### Admin — `/admin` (`admin.routes.ts`, requires `admin`)

- `GET /admin/users` — paginated user list with search.
- `GET /admin/users/:id` — user detail.
- `PATCH /admin/users/:id/toggle-active` — activate/deactivate.
- `PATCH /admin/users/:id/role` — assign role.
- `DELETE /admin/users/:id` — delete user (soft delete).
- `GET /admin/roles` — list roles.

#### RBAC

- System roles: `super_admin`, `admin`, `user` (`shared/constants/roles.ts`).
- Permission slugs (`resource:action`) seeded into `permissions` and mapped via `role_permissions`.
- The `authenticate` hook (`shared/hooks/auth.hook.ts`) verifies the JWT and populates `request.user`; the permission hook enforces roles/permissions. Routes are public unless a route plugin applies these hooks (Fastify convention).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
