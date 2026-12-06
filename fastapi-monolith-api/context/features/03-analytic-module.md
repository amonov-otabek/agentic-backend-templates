# Feature 03 — Analytics Module

- Feature ID: FEAT-03
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `fastapi-monolith-api`

> TO BUILD on the FastAPI foundation. Owns the analytics event pipeline, daily
> metric rollups, and the admin dashboard/report data.

## Goal

Own the analytics pipeline: ingest analytics events, roll them up into daily
metrics, and serve admin dashboard aggregates and reports (DAU/MAU). Consumes
domain events from other modules to populate metrics.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Routes work: `/analytics/events` (POST/GET), `/metrics`, `/dashboard`, `/reports/dau`, `/reports/mau`.
- [ ] Event-ingestion subscriber writes incoming domain events into `analytics_events`.
- [ ] Daily rollup job runs and populates `analytics_metrics`.
- [ ] DAU/MAU + dashboard return correct numbers for the data that exists (e.g. signups now; payment metrics light up once that module is active).
- [ ] Dashboard/report endpoints are admin-only; ingestion validated by Pydantic.
- [ ] Lint (ruff), typecheck (mypy), migrations (alembic), and tests pass.

## Contract

### Database tables (SQLAlchemy models — this module owns)

- `analytics_events` — id, event_type, actor_id, properties(jsonb), occurred_at, created_at
- `analytics_metrics` — id, metric_key, dimension, value, period_date (rollup output)

### Events consumed

`user.registered` · `payment.*` (and other domain events as modules land)

### Events emitted

None (read/rollup module).

## Notes

### Scope

#### Router — prefix `/api/v1/analytics` (admin role for dashboard/reports)

- `POST /analytics/events` — ingest an analytics event.
- `GET /analytics/events` — query raw events (paginated, filterable).
- `GET /analytics/metrics` — query rolled-up metrics.
- `GET /analytics/dashboard` — dashboard aggregate.
- `GET /analytics/reports/dau` · `GET /analytics/reports/mau`.

#### Pipeline

- A Kafka subscriber (`subscribers/analytic.subscriber`) ingests domain events into `analytics_events`.
- A daily rollup job (`service/rollup_service` + `queue/analytic.jobs`, scheduled) aggregates events into `analytics_metrics`.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
