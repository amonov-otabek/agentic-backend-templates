# Feature 03 — Analytic Module

- Feature ID: FEAT-03
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `express-monolith-api`

> Reference implementation (not shipped — this template contains docs only, so every
> capability starts unbuilt): **implemented + tested** (`src/modules/analytic-module/`).
> The analytics / dashboard / report controllers and their services
> (`event`, `metric`, `rollup`, `report`) are real, `analytic.subscriber` is a
> working Kafka consumer, the daily rollup runs as a cron job, and integration
> tests ship (`tests/analytic.test.ts` — legacy location; moves to `test/modules/analytic-module/` per FEAT-08). This spec documents the surface so a
> derived project can extend it with project-specific dashboards/funnels.

## Goal

Own the analytics event pipeline, metric rollups, and the admin dashboard data.
Ingest domain events, roll them into daily metrics, and serve the `admin`
dashboard plus reports.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Routes work: `/analytics/events` (POST + GET), `/metrics`, `/dashboard`, `/reports/dau`, `/reports/mau`.
- [ ] Ingestion subscriber + the `analytics:daily-rollup` cron (01:00) run and populate `analytics_metrics`.
- [ ] DAU/MAU + dashboard return correct numbers for the data that exists (e.g. identity signups).
- [ ] All SQL lives in repositories (raw parameterized); responses use the envelope.
- [ ] Subscribers dedupe via `processed_events`; consume errors are logged, not swallowed.
- [ ] Dashboard/report routes are `admin`-only (auth + permission middleware).
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `analytics_events` — id, user_id, name, type (signup/signin/reset_password/update_profile), properties (jsonb), metadata (jsonb), created_at, updated_at
- `analytics_metrics` — id, name (enum of count_* metrics), value (integer), dimensions (jsonb), period (daily/weekly/monthly), period_at (timestamptz), created_at, updated_at

### Events emitted / consumed

- Consumed: domain events from topic `user.events` via `analytic.subscriber`
  (`UserSignedUp`, `UserLoggedIn`, `PasswordChanged`); deduped through `processed_events`.
- Emitted: none.

## Notes

### Scope

#### Routes (analytics.controller + dashboard.controller + report.controller)

- `POST /api/v1/analytics/events` — ingest an analytics event.
- `GET /api/v1/analytics/events` — query raw events (paginated).
- `GET /api/v1/analytics/metrics` — query rolled-up metrics.
- `GET /api/v1/analytics/dashboard` — dashboard aggregate (`admin`).
- `GET /api/v1/analytics/reports/dau` · `GET /api/v1/analytics/reports/mau`.

#### Pipeline

- Event ingestion subscriber (`subscribers/analytic.subscriber`) consuming domain
  events from topic `user.events` into `analytics_events`
  (`UserSignedUp`→`signup`, `UserLoggedIn`→`signin`, `PasswordChanged`→`reset_password`).
- Daily rollup runs as a **cron job** (`jobs/analytic.jobs.ts`, schedule
  `0 1 * * *` / 01:00, job name `analytics:daily-rollup`) via `services/rollup.service`,
  pre-aggregating yesterday's events into `analytics_metrics`. There is no `queue/`
  directory in this module — the rollup is cron-driven, not queue-driven.
- Out of scope: project-specific dashboards/funnels — added per project once the
  domain events that feed them exist.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
