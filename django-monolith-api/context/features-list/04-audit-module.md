# Feature 04 — Audit Module

- Feature ID: FEAT-04
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: FEAT-02 (identity)

> TO BUILD — empty project. This spec describes the planned `apps/audit`
> Django app.

## Goal

Own the immutable audit trail and security alerts. Records sensitive actions
(admin actions, role assignments, suspensions, logins) with tamper-evident
timestamps, and surfaces security alerts. The compliance backbone.

## Scope (DRF endpoints — `apps/audit/urls.py`)

- `GET /api/v1/audit` — admin audit-log viewer with filters (actor, action, entity, date range), paginated.
- `GET /api/v1/audit/alerts` — list security alerts.
- `PATCH /api/v1/audit/alerts/:id/resolve` — resolve an alert.
- Append-only audit-log subscriber (`apps/audit/subscribers.py`) on sensitive domain events, plus Django signals for in-process admin actions.

### Out of scope
- Project-specific retention windows and alert rules beyond a default policy (extend per project).

## Database tables (Django models — `apps/audit/models.py`)

- `AuditLog` — id, actor (user FK, nullable), action, entity_type, entity_id, metadata (JSONField), ip, created_at. **Immutable**: append-only; never UPDATE/DELETE rows.
- `SecurityAlert` — id, type, subject (user FK, nullable), severity, details (JSONField), resolved_at, created_at.

## Events

- Emitted: none.
- Consumed (Kafka subscriber + Django signals): `user.role_assigned`, `user.suspended`, `user.reactivated`, `user.logged_in`, `payment.refunded`, and other sensitive domain events.

## Acceptance criteria

- [ ] Audit log is append-only (repository exposes create + read only; no update/delete paths).
- [ ] Admin audit viewer supports actor/action/entity/date filters, paginated, `admin` role only.
- [ ] Security alerts are created from configured patterns and can be listed + resolved.
- [ ] The subscriber dedupes via `processed_events` (idempotent).
- [ ] All ORM access in `repositories.py`; views thin; output via serializers/envelope.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Tasks (optional)

<!-- Leave for /parse-features to decompose. -->
