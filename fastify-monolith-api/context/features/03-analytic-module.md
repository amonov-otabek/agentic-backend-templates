# Feature 03 — Analytic Module

- Feature ID: FEAT-03
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastify-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED + tested (`src/modules/analytic-module/` — routes mounted in `server.ts`, rollup job registered, subscriber live, `tests/analytic.test.ts` — legacy location; moves to `test/modules/analytic-module/` per FEAT-08)

## Goal

Own the analytics event pipeline, metric rollups, and the admin dashboard data.
Ingest domain events, roll them into daily metrics, and serve the admin dashboard
plus DAU/MAU reports.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /analytics/events` ingests and persists to `analytics_events`; `GET /analytics/events` returns them paginated with filters.
- [ ] `analytic.subscriber` consumes the `user.events` topic (mapping `UserSignedUp`/`UserLoggedIn`/`PasswordChanged`) and writes events idempotently (no double-count on redelivery).
- [ ] The daily rollup job populates `analytics_metrics` from raw events.
- [ ] `GET /analytics/metrics`, `/dashboard`, `/reports/dau`, `/reports/mau` return correct numbers for the data that exists; all admin-gated.
- [ ] All responses use the standard envelope; lists paginated via `meta`.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (owned by this module)

- `analytics_events` (migration 016) — `id`, `user_id` (nullable FK), `name`, `type` (`signup`/`signin`/`reset_password`/`update_profile`), `properties` (jsonb), `metadata` (jsonb), `created_at`, `updated_at`.
- `analytics_metrics` (migration 017) — `id`, `name` (a `count_*` enum), `value`, `dimensions` (jsonb), `period` (`daily`/`weekly`/`monthly`), `period_at`, `created_at`, `updated_at`.

### Events emitted

None.

### Events consumed

`user.events` ONLY (PascalCase names). The subscriber maps `UserSignedUp` → `signup`,
`UserLoggedIn` → `signin`, `PasswordChanged` → `reset_password` and records them into
`analytics_events`; the rollup job turns these into daily metrics. It does NOT consume
`payment.*` or any other topic.

## Notes

### Scope

All routes mount under `/api/v1` and are wired end to end (route plugins,
services, repositories, the subscriber, and the rollup job all live and run).

#### Analytics — `/analytics` (`analytics.routes.ts`)

- `POST /analytics/events` — ingest an analytics event.
- `GET /analytics/events` — query raw events (paginated, filterable by type/actor/date).
- `GET /analytics/metrics` — query rolled-up metrics.
- `GET /analytics/dashboard` — dashboard aggregate.

#### Reports — `/analytics/reports` (`report.routes.ts`)

- `GET /analytics/reports/dau` — daily active users.
- `GET /analytics/reports/mau` — monthly active users.

#### Pipeline

- `analytic.subscriber.ts` consumes the `user.events` Kafka topic and ingests mapped events into `analytics_events` (idempotent via `processed_events`).
- The rollup service + `analytic.jobs.ts` run a daily rollup (via `croner`, registered through `registerAnalyticJobs()` in `server.ts`) that aggregates events into `analytics_metrics`.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
