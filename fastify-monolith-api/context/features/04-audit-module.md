# Feature 04 — Audit Module

- Feature ID: FEAT-04
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastify-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED (`src/modules/audit-module/`)

## Goal

Own the immutable audit trail and security alerts. Record sensitive domain events
(admin actions, role assignments, logins) with tamper-evident timestamps, and
surface a security-alert workflow for the admin. Compliance backbone.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Audit log is append-only: the repository only INSERTs; no UPDATE/DELETE path exists for `audit_logs`.
- [ ] Identity services record sensitive events via direct `auditService.log()` calls (fire-and-forget) with `user_id`, `action`, `entity`, and merged `metadata` — there is no Kafka subscriber.
- [ ] `GET /audit` returns a paginated, filterable log — `admin` only.
- [ ] `GET /audit/alerts` lists alerts and `PATCH /audit/alerts/:id/resolve` marks one resolved (`is_resolved`, `resolved_at`).
- [ ] Flagged auth patterns raise a `security_alert` via direct `alertService.create()` calls from `auth.service`.
- [ ] All responses use the standard envelope; lists paginated via `meta`.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (owned by this module)

- `audit_logs` (migration 014) — `id`, `user_id` (nullable FK), `action`, `entity`, `entity_id`, `metadata` (jsonb, holds `{ ip_address, user_agent, ... }`), `created_at`. There is no separate `entity_type`/`ip_address`/`user_agent` column. **Append-only** (insert-only repository).
- `security_alerts` (migration 015) — `id`, `user_id` (nullable), `type`, `severity`, `message`, `metadata` (jsonb), `is_resolved`, `resolved_at`, `created_at`, `updated_at`.

### Events emitted

None.

### Events consumed

None. Audit entries arrive via direct `auditService.log()` calls (see Logging
mechanism above), not via Kafka.

## Notes

### Scope

All routes mount under `/api/v1` and require the `admin` role.

#### Audit logs — `/audit` (`audit.routes.ts`)

- `GET /audit` — paginated audit-log viewer with filters (actor, action, entity type/id, date range).

#### Security alerts — `/audit/alerts` (`alert.routes.ts`)

- `GET /audit/alerts` — list security alerts (filterable by type/severity/resolved).
- `PATCH /audit/alerts/:id/resolve` — resolve an alert.

#### Logging mechanism (direct calls, NOT a subscriber)

- Audit logging is **synchronous and direct**: identity services (`auth.service`,
  `password.service`, `admin.service`, `verification.service`, `twofa.routes`) call
  `auditService.log(...)` directly — fire-and-forget (`void auditService.log(...)`),
  so a DB hiccup never blocks the request. Each call inserts one append-only row.
- `audit.subscriber.ts` is an **empty placeholder** (`export {}`). There is no Kafka
  subscriber consuming events into `audit_logs`, and no `processed_events` dedupe path
  for audit. Do not describe audit as event-driven.
- `auditService.log` accepts `{ userId?, action, entity?, entityId?, ipAddress?, userAgent?, metadata? }`; `ip_address`/`user_agent` and any caller metadata are merged into the `metadata` jsonb column.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
