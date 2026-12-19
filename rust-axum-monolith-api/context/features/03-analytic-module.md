# Feature 03 — Analytic Module

- Feature ID: FEAT-03
- Status: todo
- Depends on: FEAT-02 (identity)
- App: `rust-axum-monolith-api`
- Contract: pending

> Build it with "build FEAT-03"; `/review 03` records what works. Code in `src/modules/analytic/`, specs in `test/modules/analytic/`.

## Goal

Own the analytics event pipeline, metric rollups, and the admin dashboard data: ingest
domain events, roll them into daily metrics, and serve the `admin` dashboard plus reports.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Routes work: `/analytics/events` (POST + GET), `/analytics/metrics`, `/analytics/dashboard`, `/analytics/reports/dau`, `/analytics/reports/mau`.
- [ ] The ingestion subscriber (`src/modules/analytic/subscriber.rs`) consumes `user.events` and dedupes via `processed_events`.
- [ ] The daily rollup job (`tokio-cron-scheduler`, 01:00 UTC) is registered at boot, populates `analytics_metrics`, and is safe to re-run.
- [ ] DAU / MAU + dashboard return correct numbers for the data that exists.
- [ ] Read routes are `admin`-only; ingestion requires authentication.
- [ ] Responses use the envelope; all SQL in `repository.rs` via `sqlx::query_as!`.
- [ ] fmt, clippy (`-D warnings`), `cargo build --release`, and `cargo test --test spec` pass.

## Contract

### Database tables (this module owns)

- `analytics_events` — id, user_id, name, type, properties (jsonb), metadata (jsonb), created_at
- `analytics_metrics` — id, name, value (bigint), dimensions (jsonb), period (daily/weekly/monthly), period_at (timestamptz), created_at, updated_at; UNIQUE (name, period, period_at, dimensions)

### Events emitted / consumed

- Consumed (topic `user.events`): `UserSignedUp`, `UserLoggedIn`, `PasswordChanged`.
- Emitted: none.

## Notes

### Rules

- The rollup upserts (`ON CONFLICT … DO UPDATE`), so a re-run never double-counts.
- Consumer errors are logged with the event id and retried; they are never swallowed.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
