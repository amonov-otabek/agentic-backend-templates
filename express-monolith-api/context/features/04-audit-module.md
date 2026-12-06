# Feature 04 — Audit Module

- Feature ID: FEAT-04
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `express-monolith-api`

> Reference implementation (not shipped — this template contains docs only, so every
> capability starts unbuilt): **implemented** (`src/modules/audit-module/`). Free-form audit
> logging and the admin viewer ship working. Note: `subscribers/audit.subscriber.ts`
> is an empty placeholder — wiring it to domain events is the remaining work.

## Goal

Own the immutable audit trail and security alerts. Record sensitive actions
(admin operations, role changes, security events) with tamper-evident
timestamps, and give `admin` a filterable viewer plus an alert workflow.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Audit log is append-only; rows are never UPDATEd or DELETEd.
- [ ] `GET /api/v1/audit` returns a filterable, paginated log (`admin` only).
- [ ] `GET /api/v1/audit/alerts` lists alerts; `PATCH /audit/alerts/:id/resolve` resolves one.
- [ ] `audit.subscriber` consumes sensitive domain events and appends audit rows; deduped via `processed_events`.
- [ ] All SQL in repositories; responses use the envelope; errors i18n-localized.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `audit_logs` — id, actor_id, action, entity_type, entity_id, metadata (jsonb), ip, created_at **(immutable — never UPDATE/DELETE)**
- `security_alerts` — id, type, subject_id, severity, details (jsonb), resolved_at, created_at

### Events emitted / consumed

- Consumed: `RoleAssigned` and other sensitive identity/account events via Kafka
  (deduped through `processed_events`).
- Emitted: none.

## Notes

### Scope

#### Routes (audit.controller + alert.controller)

- `GET /api/v1/audit` — `admin` audit-log viewer with filters (actor, action, entity, date).
- `GET /api/v1/audit/alerts` — list security alerts.
- `PATCH /api/v1/audit/alerts/:id/resolve` — resolve an alert.

#### Pipeline

- Append-only audit-log writes (free-form logging persists to `audit_logs`).
- `subscribers/audit.subscriber` — subscribes to sensitive domain events
  (e.g. `RoleAssigned`, account lifecycle) and appends audit rows. Currently an
  empty placeholder; build it out.
- Out of scope: project-specific alert rules and retention policies — added per project.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
