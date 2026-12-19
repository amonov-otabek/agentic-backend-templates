# Feature 04 — Audit Module

- Feature ID: FEAT-04
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `typescript-nestjs-monolith-api`
- Contract: pending

> Build it with "build FEAT-04"; `/review 04` records what works.

## Goal

Own the immutable audit trail and security alerts: record sensitive actions
(role assignments, password changes, admin actions) append-only with
tamper-evident timestamps, and give admins a filterable viewer plus alert
triage. Compliance backbone.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Audit log is append-only — rows are only INSERTed, never UPDATEd or DELETEd.
- [ ] `audit.subscriber` records sensitive events (role assigned, password changed, admin actions) into `audit_logs`, idempotently.
- [ ] `GET /audit` viewer supports actor/action/entity/date filters with pagination.
- [ ] `GET /audit/alerts` lists alerts; `PATCH /audit/alerts/:id/resolve` marks resolved with `resolved_at`.
- [ ] All audit/alert routes are RBAC-gated (`AUDIT_READ` / `AUDIT_MANAGE`).
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `audit_logs` — id, user_id, action, entity, entity_id, metadata(jsonb), created_at — **immutable: append-only, never UPDATE/DELETE**.
- `security_alerts` — id, user_id, type, severity, message, metadata(jsonb), is_resolved, resolved_at, created_at, updated_at.

### Events consumed

`user.events` (`RoleAssigned`, `PasswordChanged`, `UserLoggedIn`) and other
sensitive domain events via `audit.subscriber`; idempotent via `processed_events`.

## Notes

### Scope (real endpoints — all under `/api/v1`)

`audit.controller` (`@Controller('audit')`) + `alert.controller` (`@Controller('audit/alerts')`):

- `GET /audit` — paginated audit-log viewer with filters (actor, action, entity, date) (`@RequirePermissions(AUDIT_READ)`).
- `GET /audit/alerts` — list security alerts (`AUDIT_READ`).
- `PATCH /audit/alerts/:id/resolve` — resolve an alert (`AUDIT_MANAGE`).
- Append-only audit-log subscriber (`audit.subscriber`) reacting to sensitive
  domain events (`RoleAssigned`, `PasswordChanged`, admin actions). Started at boot in `main.ts`;
  deduped via `processed_events`.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
