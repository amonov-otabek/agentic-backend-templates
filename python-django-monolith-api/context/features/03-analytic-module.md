# Feature 03 — Analytics Module

- Feature ID: FEAT-03
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `python-django-monolith-api`
- Contract: pending

> Build it with "build FEAT-03"; `/review 03` records what works.

## Goal

Own the analytics event pipeline, metric rollups, and the admin dashboard
data. Ingests domain events, rolls them into daily metrics via a Celery beat
job, and serves the admin dashboard + reports.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Endpoints work: `/analytics/events` (POST/GET), `/metrics`, `/dashboard`, `/reports/dau`, `/reports/mau`.
- [ ] The ingestion subscriber persists incoming domain events as `AnalyticsEvent` rows (idempotent via `processed_events`).
- [ ] The daily rollup Celery beat task populates `analytics_metrics`.
- [ ] DAU/MAU + dashboard return correct numbers for the data that exists.
- [ ] All ORM access in `repositories.py`; views thin; output via serializers/envelope.
- [ ] Admin-only endpoints enforce the `admin` role; ingestion auth per config.
- [ ] Lint (ruff), typecheck (mypy), migrations, and tests pass.

## Contract

### Database tables (Django models — `apps/analytics/models.py`)

- `AnalyticsEvent` — id, event_type, actor (user FK, nullable), properties (JSONField), occurred_at.
- `AnalyticsMetric` — id, metric_key, dimension, value, period_date (rollup output; unique per key+dimension+period).

### Events

- Emitted: none.
- Consumed (Kafka subscriber): `user.registered`, `payment.*`, and other domain events as owning apps publish them.

## Notes

### Scope (DRF endpoints — `apps/analytics/urls.py`)

- `POST /api/v1/analytics/events` — ingest an analytics event.
- `GET /api/v1/analytics/events` — query raw events (paginated, filterable).
- `GET /api/v1/analytics/metrics` — query rolled-up metrics.
- `GET /api/v1/analytics/dashboard` — dashboard aggregate (admin).
- `GET /api/v1/analytics/reports/dau` · `GET /api/v1/analytics/reports/mau`.
- Event-ingestion subscriber (`apps/analytics/subscribers.py`) on domain events + a daily rollup Celery beat task (`apps/analytics/tasks.py`) that populates `analytics_metrics`.

#### Out of scope
- Domain-specific dashboard panels beyond DAU/MAU + raw counts (extend per project).

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
