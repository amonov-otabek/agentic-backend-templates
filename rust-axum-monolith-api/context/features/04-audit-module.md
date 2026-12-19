# Feature 04 — Audit Module

- Feature ID: FEAT-04
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `rust-axum-monolith-api`
- Contract: pending

> Build it with "build FEAT-04"; `/review 04` records what works. Code in `src/modules/audit/`, specs in `test/modules/audit/`.

## Goal

Own the immutable audit trail and security alerts: record sensitive actions (admin
operations, role changes, security events) and give `admin` a filterable viewer plus an
alert workflow.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] The audit log is append-only; rows are never updated or deleted (enforced by a DB trigger or revoked privileges, not only by code).
- [ ] `GET /audit` returns a filterable, paginated log (`admin` only).
- [ ] `GET /audit/alerts` lists alerts; `PATCH /audit/alerts/:id/resolve` resolves one.
- [ ] The subscriber (`src/modules/audit/subscriber.rs`) consumes sensitive domain events and appends audit rows; deduped via `processed_events`.
- [ ] Responses use the envelope; all SQL in `repository.rs` via `sqlx::query_as!`; errors i18n-localized.
- [ ] fmt, clippy (`-D warnings`), `cargo build --release`, and `cargo test --test spec` pass.

## Contract

### Database tables (this module owns)

- `audit_logs` — id, actor_id, action, entity_type, entity_id, metadata (jsonb), ip, created_at **(immutable)**
- `security_alerts` — id, type, subject_id, severity, details (jsonb), resolved_at, resolved_by, created_at

### Events emitted / consumed

- Consumed: `RoleAssigned`, `LoginRateLimited`, `PasswordChanged` and other sensitive
  identity events (deduped through `processed_events`).
- Emitted: none.

## Notes

### Rules

- Repeated `LoginRateLimited` for one subject within 15 minutes raises one `security_alerts` row, not many.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
