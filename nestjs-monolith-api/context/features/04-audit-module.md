# Feature 04 — Audit Module

- Feature ID: FEAT-04
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `nestjs-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED (HTTP side) — free-form audit logging persists to
  `audit_logs`; admin viewer + alerts endpoints work, with a real test
  (`tests/audit.spec.ts` — legacy location; moves to `test/modules/audit-module/` per FEAT-08). KNOWN GAP: `subscribers/audit.subscriber.ts` is an empty
  placeholder (`export {}`) and is NOT started in `main.ts` — no domain events are
  recorded automatically. Wire it to consume sensitive events.

## Goal

Own the immutable audit trail and security alerts: record sensitive actions
(role assignments, password changes, admin actions) append-only with
tamper-evident timestamps, and give admins a filterable viewer plus alert
triage. Compliance backbone.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Audit log is append-only — rows are only INSERTed, never UPDATEd or DELETEd.
- [ ] UNMET / BUILD-OUT: `audit.subscriber` records sensitive events (role assigned, password changed, admin actions) into `audit_logs`, idempotently. Currently the subscriber is an empty `export {}` and is not started in `main.ts`, so this is not implemented.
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
  domain events (`RoleAssigned`, `PasswordChanged`, admin actions). NOT YET BUILT —
  the file is an empty `export {}` and is not started at boot.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
