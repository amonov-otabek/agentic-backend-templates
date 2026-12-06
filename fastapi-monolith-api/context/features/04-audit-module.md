# Feature 04 — Audit Module

- Feature ID: FEAT-04
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastapi-monolith-api`

> TO BUILD on the FastAPI foundation. Owns the immutable audit trail and
> security alerts — the compliance backbone.

## Goal

Own the immutable, append-only audit trail and security alerts. Record sensitive
admin actions, role changes, and other security-relevant domain events with
tamper-evident timestamps, and expose an admin viewer plus an alert workflow.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Audit log is immutable and append-only — the repository never issues UPDATE/DELETE on `audit_logs`.
- [ ] Admin audit viewer works with actor/action/entity/date filters and pagination.
- [ ] Security alerts can be listed and resolved (`resolved_at` set).
- [ ] The subscriber records sensitive domain events; duplicate events are deduped via `processed_events`.
- [ ] All audit endpoints are admin-only.
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Contract

### Database tables (SQLAlchemy models — this module owns)

- `audit_logs` — id, actor_id, action, entity_type, entity_id, metadata(jsonb), ip, created_at **(immutable — never UPDATE/DELETE)**
- `security_alerts` — id, type, subject_id, severity, details(jsonb), resolved_at, created_at

### Events consumed

`user.role_assigned` · `user.suspended` · `user.reactivated` · payment/admin actions and other sensitive domain events.

### Events emitted

None (sink module).

## Notes

### Scope

#### Router — prefix `/api/v1/audit` (admin role only)

- `GET /audit` — audit-log viewer with filters (actor, action, entity, date range; paginated).
- `GET /audit/alerts` — list security alerts.
- `PATCH /audit/alerts/{id}/resolve` — resolve an alert.

#### Subscriber

- An append-only audit-log subscriber (`subscribers/audit.subscriber`) consumes sensitive domain events and writes immutable rows. Consumer idempotency via `processed_events`.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
