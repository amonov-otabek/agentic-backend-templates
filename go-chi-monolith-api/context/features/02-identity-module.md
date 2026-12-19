# Feature 02 — Identity Module

- Feature ID: FEAT-02
- Status: todo
- Depends on: FEAT-01 (setup)
- App: `go-chi-monolith-api`
- Contract: pending

> Build it with "build FEAT-02"; `/review 02` records what works. Code in `internal/modules/identity/`, specs in `test/modules/identity/`.

## Goal

Implement the full authentication and identity layer: sign-up / sign-in / refresh /
logout, email + phone verification, password reset/change, 2FA (TOTP), OAuth, sessions,
devices, security summary, profile, and admin user management with RBAC. Every other
module depends on this for identity and authorization.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /auth/sign-up` (email/phone + password, Argon2id (`alexedwards/argon2id`)) creates a `user` and emits `UserSignedUp` through the outbox.
- [ ] `POST /auth/sign-in` issues an access + refresh JWT pair; with 2FA enabled it returns a 2FA challenge instead.
- [ ] Bad credentials → 401 `INVALID_CREDENTIALS`; sign-in and resend are rate-limited (Redis).
- [ ] Email verification (code + magic link) and phone verification work; resend works.
- [ ] Forgot / reset / change password flows work; no plaintext password is stored or logged.
- [ ] 2FA setup → enable → sign-in challenge → disable (TOTP via `pquerna/otp`) full cycle.
- [ ] Refresh rotation: a new pair is issued and the old refresh token is rejected immediately after.
- [ ] Sessions list / revoke / revoke-all; devices list / trust / remove; security summary.
- [ ] OAuth callback creates or links a user (gated by `OAUTH_CALLBACK_SECRET`); providers list + unlink.
- [ ] Profile `GET`/`PATCH /profile/me`, public `/profile/:id`, avatar upload to S3-compatible storage (`aws-sdk-go-v2/s3`).
- [ ] Admin: users list (search) / get / toggle-active / role / delete + roles list (`admin` only); deactivated or soft-deleted users are hidden from non-admin queries.
- [ ] Every route except sign-up / sign-in / verify* / forgot / reset / oauth-callback is protected by the `auth.Required` middleware.
- [ ] Errors are i18n-localized by `ErrorCode`; tests assert on `error.code`, never on message text.
- [ ] `golangci-lint run`, `go vet ./...`, `go build ./...`, and `go test ./test/...` pass.

## Contract

### Database tables

- `users` — id, email, phone, password_hash, display_name, status, language, timestamps, `deleted_at`
- `roles` · `permissions` · `role_permissions` — RBAC
- `sessions` — id, user_id, refresh_token_hash, device_id, expires_at
- `verification_tokens` — email code + magic link + phone code
- `devices` — id, user_id, platform, trusted, last_seen_at
- `oauth_accounts` — id, user_id, provider, provider_user_id, email
- `two_factor_auth` — id, user_id, secret (encrypted), enabled
- `security_settings` — id, user_id, two_fa_enabled, last_password_change, last_login_at
- `avatars` — id, user_id, url, storage_key

### Events emitted / consumed

- Emitted (topic `user.events`): `UserSignedUp` · `UserLoggedIn` · `UserLoggedOut` ·
  `LoginRateLimited` · `PasswordChanged` · `RoleAssigned`.
- Consumed: none — identity is upstream. `UserSignedUp` is consumed by message (welcome
  email), analytic, audit and notification.

## Notes

### Rules

- Refresh tokens are stored hashed (SHA-256), never raw; rotation revokes the previous one
  in the same transaction.
- Argon2id hashing runs off the async runtime (blocking pool).
- The 2FA secret is encrypted at rest with a key from env.
- Code lives in `internal/modules/identity/` (split `handlers` / `service` / `repository` per sub-area
  when a file passes ~400 lines: `auth_*`, `profile_*`, `admin_*`).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
