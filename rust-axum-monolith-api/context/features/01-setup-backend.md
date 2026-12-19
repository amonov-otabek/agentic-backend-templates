# Feature 01 — Backend Setup & Scaffold

- Feature ID: FEAT-01
- Status: todo
- Depends on: none (the foundation — every other feature depends on it)
- App: `rust-axum-monolith-api`
- Contract: not needed (project scaffold — health endpoints only)

> Source of truth for the project scaffold. Build it with "build FEAT-01"; `/review 01` records what works.
> No module feature may start until this feature builds and boots green.

## Goal

Stand up the API as a runnable Axum modular monolith: validated config, PostgreSQL with
SQLx migrations, Redis / Kafka / RabbitMQ wired, health endpoints, the envelope and shared
middleware in place, and a clean `cargo build --release` + boot. This is the first thing
proven runnable — not a domain module.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `cargo build` succeeds on the pinned toolchain; `Cargo.lock` and `rust-toolchain.toml` are committed; `cargo deny check` passes.
- [ ] `.env.example` lists every key with placeholders; `.env` is gitignored; `configs/env.rs` loads a typed `Config` and exits with a clear message on a missing or invalid key (secrets < 32 chars rejected).
- [ ] `docker compose -f docker/compose/docker-compose.images.yml up` brings up Postgres + Redis + Kafka + RabbitMQ on one named network; `.env.example` documents service-name and `localhost` hosts.
- [ ] `sqlx migrate run` applies all migrations on a fresh database and is a no-op on re-run; `.sqlx/` offline data is committed and `SQLX_OFFLINE=true cargo build` works.
- [ ] `AppState` holds the pool, Redis pool, Kafka producer, RabbitMQ channel and providers; all connect on boot.
- [ ] `cargo run` boots; `GET /health` → 200; `GET /health/ready` → 200 with every dependency up, 503 if one is down.
- [ ] The envelope (`shared/response.rs`), `AppError` with `ErrorCode`, request-id + trace + CORS + timeout + body-limit layers are in place; unknown routes return the 404 envelope.
- [ ] Swagger UI renders at `/api/docs` from `utoipa`; `routes.rs` nests module routers under `/api/v1`.
- [ ] The outbox (`domain_events`) + sweeper and `processed_events` exist; the sweeper publishes pending rows to Kafka.
- [ ] Graceful shutdown on SIGTERM drains HTTP, stops the sweeper and consumers, closes the pool within the 15 s guard.
- [ ] The `test/` harness exists (`main_spec.rs`, `app_spec.rs`, `setup.rs`, `helpers.rs`, `[[test]] spec` + `e2e` in `Cargo.toml`) and `cargo test --test spec` passes on a clean checkout.
- [ ] fmt, clippy (`-D warnings`), `cargo build --release`, and `cargo test --test spec` pass; the Docker image builds (cargo-chef → distroless).

## Contract

### Database tables

This feature owns the migration setup and the cross-cutting tables not owned by one module:

- `domain_events` — transactional outbox rows (written in the caller's transaction).
- `processed_events` — consumer idempotency (event_id PK, consumer, processed_at).

Domain tables are owned by their modules (FEAT-02..07).

### Environment variables

`APP_ENV`, `PORT`, `DATABASE_URL`, `REDIS_URL`, `KAFKA_BROKERS`, `RABBITMQ_URL`,
`JWT_ACCESS_SECRET`, `JWT_REFRESH_SECRET`, `JWT_ACCESS_TTL`, `JWT_REFRESH_TTL`,
`CORS_ORIGINS`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `SMTP_*`, `TWILIO_*`,
`TELEGRAM_BOT_TOKEN`, `S3_*`, `OAUTH_CALLBACK_SECRET`, `TOTP_ENCRYPTION_KEY`.

## Notes

None.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
