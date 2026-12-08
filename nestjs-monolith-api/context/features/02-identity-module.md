# Feature 02 — Identity Module

- Feature ID: FEAT-02
- Status: todo
- Depends on: FEAT-01 (setup)
- App: `nestjs-monolith-api`

> Source of truth for this feature. Build it with "build FEAT-02"; `/review 02` records what works. Identity exists in the reference
> implementation only (not shipped — this template contains docs only); this spec is the contract to build.

## Goal

Implement the full authentication and identity layer through NestJS-native
mechanisms (controllers, services, global guards, decorators, the
`ZodValidationPipe`). All auth is owned exclusively by the identity module — no
other module performs auth checks. Every other module depends on this one.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `sign-up` (email/phone + password, bcryptjs) creates a `user` and emits `UserSignedUp` (direct Kafka publish).
- [ ] `sign-in` issues an access + refresh JWT pair and emits `UserLoggedIn`; when 2FA is enabled, returns a 2FA challenge instead of tokens.
- [ ] Bad credentials → 401 (`error.code` asserted, not message text); resend/sign-in rate-limited.
- [ ] Email verification (6-digit code + magic link) and phone verification (Telegram) work; resend works and is rate-limited; codes are single-use with Redis TTL and deleted after success.
- [ ] forgot / reset / change-password flows work with bcryptjs; no plaintext; `PasswordChanged` emitted on change.
- [ ] 2FA full cycle: setup (TOTP secret + QR) → enable → sign-in challenge verify → disable; status endpoint reflects state.
- [ ] Refresh rotation: a new pair is issued and the old refresh token is rejected immediately after; `logout` deletes the session and emits `UserLoggedOut`.
- [ ] Sessions list/revoke/revoke-all; devices list/trust/remove; security summary.
- [ ] Google OAuth callback creates/links a user (gated by `OAUTH_CALLBACK_SECRET`); providers list + unlink.
- [ ] `admin/users/:id/role` assigns a role (RBAC-gated) and emits `RoleAssigned`; `super_admin`/`admin`/`user` seeded; non-admin queries exclude deactivated/soft-deleted users.
- [ ] Profile get/update (incl. language), avatar upload (Cloudinary), public profile read.
- [ ] Global `JwtAuthGuard` protects every route by default; only `@Public()` routes (sign-up/sign-in/refresh/logout/verify-email-link/forgot/reset/oauth callback/2fa verify/telegram webhook) are open.
- [ ] All responses use the success/error envelope; errors carry stable `error.code`.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables

Created by template migrations 001–011:

- `roles` — id, name, description (seeded: `super_admin`, `admin`, `user`).
- `permissions` — id, slug (`resource:action`), description.
- `role_permissions` — role ↔ permission join (drives `@RequirePermissions` + `PermissionGuard`).
- `users` — id, email, phone, password_hash (bcryptjs, SALT_ROUNDS=12), display_name, avatar_url, language, status, `deleted_at`, timestamps.
- `avatars` — id, user_id, url, storage_key.
- `sessions` — id, user_id, refresh token hash, device_id, expires_at.
- `verification_tokens` — email code + magic-link + phone code.
- `devices` — id, user_id, platform, trusted, last_seen_at.
- `oauth_accounts` — id, user_id, provider, provider_user_id, email.
- `two_factor_auth` — id, user_id, secret, enabled.
- `security_settings` — id, user_id, two_factor_enabled, last_password_change, last_login_at, ...

### Redis keys

- `verify:{channel}:{userId}` → `{ code_hash, attempts }` (verification codes, short TTL).
- `verify:rate:{identifier}` → counter (resend rate limiting).
- `session:{sessionId}` → cached session data (TTL ~ access-token life).

### Events emitted

Published directly via `eventService.publish()` → `producer.send()` → Kafka topic
`user.events` (`events/event.topics.ts`). Publishing is best-effort after the DB
write — the transactional outbox is scaffolded but not wired:

- `UserSignedUp` — { user_id, email } — consumed by message (welcome email), analytics.
- `UserLoggedIn` — { user_id } — consumed by audit/analytics.
- `UserLoggedOut` — { user_id }.
- `PasswordChanged` — { user_id } — consumed by audit/notification.
- `RoleAssigned` — { user_id, role } — consumed by audit.

Note: `queue/identity.queue.ts` is an empty stub (`export {}`) — identity does no
RabbitMQ background work.

## Notes

### Scope (real endpoints — all under `/api/v1`)

#### Email / Phone Auth — `auth.controller` (`@Controller('auth')`)

- `POST /auth/sign-up` — `@Public()` register with email/phone + password (bcryptjs); auto-assign `user` role; emits `UserSignedUp`.
- `POST /auth/sign-in` — `@Public()` email/phone + password → access + refresh JWT pair; emits `UserLoggedIn`. If 2FA is enabled, returns a 2FA challenge instead of tokens.
- `POST /auth/refresh` — `@Public()` exchange a valid refresh token for a new JWT pair (rotation; old refresh invalidated).
- `POST /auth/logout` — `@Public()` invalidate the current session (delete from `sessions`); emits `UserLoggedOut`.
- `POST /auth/verify-email` — verify email via 6-digit code.
- `POST /auth/verify-email-link` — `@Public()` verify email via magic-link token.
- `POST /auth/verify-phone` — verify phone via a code delivered over Telegram.
- `POST /auth/resend-verification` — resend the email/phone code (rate-limited).
- `POST /auth/telegram/webhook` — `@Public()` Telegram bot updates (secret-token header verified against `TELEGRAM_WEBHOOK_SECRET`).
- `GET /auth/telegram/link` — deep-link to bind a Telegram chat to the account.

#### Password — `password.controller` (`@Controller('auth')`)

- `POST /auth/forgot-password` — `@Public()` start reset (email/phone).
- `POST /auth/reset-password` — `@Public()` complete reset with token + new password.
- `PATCH /auth/password` — change password (authenticated; current + new); emits `PasswordChanged`.

#### Two-Factor Auth — `twofa.controller` (`@Controller('2fa')`)

- `GET /2fa/status` · `POST /2fa/setup` (TOTP secret + QR via `otplib` + QRCode) · `POST /2fa/enable` · `POST /2fa/verify` (`@Public()` sign-in challenge → tokens) · `DELETE /2fa/disable`.

#### OAuth — `oauth.controller` (`@Controller('oauth')`)

- `POST /oauth/callback` — `@Public()` Google profile → find/create user → tokens (gated by `OAUTH_CALLBACK_SECRET` header `x-oauth-secret`; unset = disabled).
- `GET /oauth/providers` — list linked providers · `DELETE /oauth/:provider` — unlink.

#### Sessions, Devices & Security

- `GET /sessions` · `DELETE /sessions` (revoke all) · `DELETE /sessions/:id` (revoke one) — `session.controller`.
- `GET /devices` · `PATCH /devices/:id/trust` · `DELETE /devices/:id` — `device.controller`.
- `GET /security` — security settings summary (2FA state, trusted devices, last login) — `security.controller`.

#### JWT Sessions (token model)

- Access token: short-lived JWT signed with `JWT_SECRET` (`JWT_EXPIRES_TTL`, default 900s). Payload carries `sub` (userId), roles, and a session id.
- Refresh token: long-lived, signed with `JWT_REFRESH_SECRET` (`JWT_REFRESH_EXPIRES_TTL`, default 604800s), stored in `sessions`, rotated on every use. Cookie signed with `SESSION_TOKEN_SECRET`.

#### Profile — `profile.controller` (`@Controller('profile')`)

- `GET /profile/me` — current user profile · `PATCH /profile/me` — update display name, avatar, language preference.
- `POST /profile/avatar` — upload avatar (Cloudinary).
- `GET /profile/:id` — public profile read (`@RequirePermissions(USERS_READ)`).

#### Admin — `admin.controller` (`@Controller('admin')`, RBAC-gated)

- `GET /admin/users` — paginated user list with search (`USERS_READ`).
- `GET /admin/users/:id` — user detail (`USERS_READ`).
- `PATCH /admin/users/:id/toggle-active` — activate/deactivate (`USERS_UPDATE`).
- `PATCH /admin/users/:id/role` — assign role (`ROLES_ASSIGN`); emits `RoleAssigned`.
- `DELETE /admin/users/:id` — delete user (`USERS_DELETE`).
- `GET /admin/roles` — list roles (`ROLES_READ`).

Out of scope: any domain-specific roles or admin actions beyond the generic
`user`/`admin`/`super_admin` RBAC surface above.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
