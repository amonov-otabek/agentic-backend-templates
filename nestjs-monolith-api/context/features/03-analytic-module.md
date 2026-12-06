# Feature 03 — Analytic Module

- Feature ID: FEAT-03
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `nestjs-monolith-api`
- Reference implementation (not shipped — this template contains docs only, so every
  capability starts unbuilt): IMPLEMENTED — entities, repositories, services, read routes, and a
  Kafka subscriber (wired in `main.ts`, idempotent via `processed_events`) all exist,
  with a real test (`tests/analytic.spec.ts` — legacy location; moves to `test/modules/analytic-module/` per FEAT-08). KNOWN GAP: the daily rollup cron never
  runs (see below) — build that out.

## Goal

Own the analytics pipeline: ingest domain events, roll them into daily metrics
via a scheduled job, and serve the admin dashboard and DAU/MAU reports.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `POST /analytics/events` ingests and persists to `analytics_events`; read routes (`/events`, `/metrics`, `/dashboard`, `/reports/dau`, `/reports/mau`) return correctly-shaped envelopes.
- [ ] The ingestion subscriber consumes `user.events` and is idempotent (duplicate Kafka deliveries dropped via `processed_events`).
- [ ] BUILD-OUT: wire the rollup cron — `registerAnalyticJobs()` is defined but never called, so `analytics_metrics` is never populated by the schedule. Call it at boot (before `cronProvider.start()`) and confirm the rollup is safe to re-run.
- [ ] DAU/MAU + dashboard return correct numbers for the data that exists.
- [ ] Read routes are RBAC-gated (`ANALYTICS_READ`); ingestion requires auth (`@CurrentUser`), NOT `@Public()`.
- [ ] Lint, typecheck, native build, and tests pass.

## Contract

### Database tables (this module owns)

- `analytics_events` — id, user_id, name, type, properties(jsonb), metadata(jsonb), created_at.
- `analytics_metrics` — id, name, value, dimensions(jsonb), period, period_at, created_at (rollup output).

### Events consumed

`user.events` (e.g. `UserSignedUp`, `UserLoggedIn`) via `analytic.subscriber`
on the Kafka consumer group; idempotent via the `processed_events` table.

## Notes

### Scope (real endpoints — all under `/api/v1`)

`analytics.controller` (`@Controller('analytics')`) + `report.controller` (`@Controller('analytics/reports')`):

- `POST /analytics/events` — ingest an analytics event. **Authenticated** (global
  `JwtAuthGuard`; reads `@CurrentUser` for `userId`) — it is NOT `@Public()`.
- `GET /analytics/events` — query raw events (`@RequirePermissions(ANALYTICS_READ)`).
- `GET /analytics/metrics` — query rolled-up metrics (`ANALYTICS_READ`).
- `GET /analytics/dashboard` — dashboard aggregate (`ANALYTICS_READ`).
- `GET /analytics/reports/dau` · `GET /analytics/reports/mau` (`ANALYTICS_READ`).
- Event-ingestion subscriber (`analytic.subscriber`, wired at boot in `main.ts`) +
  a daily rollup job (`rollup.service`). The rollup is registered via
  `jobs/analytic.jobs.ts → registerAnalyticJobs()` onto the custom
  `shared/providers/cron.provider` (croner), NOT `@nestjs/schedule`. KNOWN GAP:
  `registerAnalyticJobs()` is never called, so the daily rollup never actually runs.

Out of scope: any domain-specific funnels, financial/revenue reports, or
fraud-pattern reports (those belong to consuming projects, not the template).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
