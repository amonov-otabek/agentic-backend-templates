# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for agents — the gates reject violations. This is the planned
foundation for the `rust-axum-monolith-api` template; keep it locked.

## Stack

| Layer            | Technology                                                        | Role |
| ---------------- | ----------------------------------------------------------------- | ---- |
| Language         | Rust (stable, edition 2024), toolchain pinned in `rust-toolchain.toml` | all source |
| Async runtime    | Tokio (multi-thread)                                              | runtime |
| Web framework    | Axum 0.8 + `tower` / `tower-http` (trace, cors, request-id, timeout, compression, body limit) | HTTP API |
| Database         | PostgreSQL 16 via **SQLx** (`PgPool`, compile-time checked `query!` / `query_as!`) | persistence |
| Migrations       | `sqlx migrate` — numbered, forward-only `.sql` files in `migrations/` | schema |
| Cache / sessions | Redis 7 via `redis` + `deadpool-redis`                            | cache, rate-limit store |
| Events           | Kafka via `rdkafka` + transactional outbox                        | async domain events |
| Job queue        | RabbitMQ via `lapin`; cron via `tokio-cron-scheduler`             | background work |
| Realtime         | Axum WebSocket (`axum::extract::ws`), JWT-authed upgrade          | push to clients |
| Validation       | `serde` + `validator` (derive) through a `ValidatedJson<T>` extractor | input validation |
| Config           | `dotenvy` (dev only) + `envy` into a typed `Config`, validated at boot | env |
| Auth             | `jsonwebtoken` (access + refresh), `argon2` passwords, `totp-rs` (2FA) | identity |
| Errors           | `thiserror` (`AppError` → `IntoResponse`); `anyhow` only in `main.rs` | error flow |
| Logging          | `tracing` + `tracing-subscriber` (JSON in prod, pretty in dev)    | structured logs |
| API docs         | `utoipa` + `utoipa-swagger-ui`                                    | `/api/docs` |
| Integrations     | `async-stripe`, `lettre` (SMTP), Twilio + Telegram via `reqwest`, `aws-sdk-s3` (S3-compatible storage), `printpdf` | providers |
| Testing          | `cargo test` (or `cargo nextest`), `#[sqlx::test]`, `tower::ServiceExt::oneshot`, `mockall`, `testcontainers` for e2e | tests |
| Quality          | `cargo fmt`, `cargo clippy -D warnings`, `cargo deny` (licences + advisories) | lint / audit |
| Build            | `cargo build --release`; Docker multi-stage with `cargo-chef` → distroless runtime | binary |

`Cargo.lock` is committed. One crate: `src/lib.rs` holds the application, `src/main.rs`
is a thin binary. Offline query checking: `cargo sqlx prepare` writes `.sqlx/`, which is
committed so builds and CI compile without a live database (`SQLX_OFFLINE=true`).

## Commands

| Action | Command |
| --- | --- |
| Dev server | `cargo watch -x run` (or `cargo run`) |
| Format check | `cargo fmt --all -- --check` |
| Lint | `cargo clippy --all-targets --all-features -- -D warnings` |
| Typecheck | `cargo check --all-targets` |
| Build (native gate) | `cargo build --release` |
| Tests | `cargo test --test spec` |
| E2E | `cargo test --test e2e -- --ignored` (needs Docker for testcontainers) |
| Migrate | `sqlx migrate run` |
| New migration | `sqlx migrate add <name>` |
| Prepare offline queries | `cargo sqlx prepare -- --all-targets` |
| Dependency audit | `cargo deny check` |
| Full dev stack (app + infra) | `docker compose -f docker/compose/docker-compose.dev.yml up` |
| Infra only (no app) | `docker compose -f docker/compose/docker-compose.images.yml up` |

Build, `/review` and `/solve` run exactly these — keep them accurate.

## Folder structure

```
Cargo.toml                 ← autotests = false; [[test]] spec + e2e (see Test structure)
rust-toolchain.toml
migrations/                ← sqlx: <timestamp>_<name>.sql, forward-only
.sqlx/                     ← offline query metadata (committed)
src/
├── main.rs                ← thin: load Config → init tracing → app::run() (graceful shutdown)
├── lib.rs                 ← pub mod declarations only
├── app.rs                 ← AppState, build_app(state) -> Router, layers, run()
├── routes.rs              ← nests every module router under /api/v1
├── configs/               ← env.rs (Config), database.rs, redis.rs, kafka.rs, rabbitmq.rs, openapi.rs
├── database/              ← migrate.rs, seed.rs, transaction helpers
├── events/                ← topics.rs, publisher.rs (writes outbox), subscribers/ (Kafka consumers)
├── queues/                ← queue names, publisher, worker runner
├── modules/<name>/        ← one folder per domain module (see Module shape)
└── shared/
    ├── middleware/        ← auth, permission, rate_limit, request_id, security headers
    ├── extractors/        ← AuthUser, ValidatedJson<T>, Pagination
    ├── providers/         ← email, sms, storage, stripe, telegram, realtime, cache, cron
    ├── errors.rs          ← AppError + ErrorCode, IntoResponse
    ├── response.rs        ← envelope types + helpers (ok, created, paginated)
    ├── constants/         ← roles, statuses
    ├── i18n/              ← translator + locales (en, ru, uz)
    ├── outbox/            ← outbox repository + sweeper
    └── utils/             ← crypto, idempotency, time

test/                      ← mirrors src/ (see Test structure)
Dockerfile                 ← cargo-chef planner / builder / distroless runtime
docker/
├── compose/               ← docker-compose.{dev,images,staging,production}.yml
├── environments/          ← postgres.env, redis.env, kafka.env, rabbitmq.env
└── images/                ← postgres/, redis/, kafka/, rabbitmq/, nginx/
```

Module folders are snake_case without a suffix: `modules/identity/`, `modules/payment/`.

### Module shape (every `modules/<name>/`)

```
mod.rs          ← pub fn router() -> Router<AppState>; declares the files below
handlers.rs     ← thin: extract → validate → call service → envelope response
service.rs      ← business logic (plain async fns taking &AppState / &PgPool)
repository.rs   ← all SQL for this module (sqlx::query_as! only)
models.rs       ← row structs (sqlx::FromRow) — no behaviour
dto.rs          ← request/response structs (serde + validator + utoipa::ToSchema)
subscriber.rs   ← Kafka consumer (optional)
worker.rs  jobs.rs  webhooks.rs   ← optional, as needed
```

Every file an agent creates must fit this tree; test files follow **Test structure**
below. New top-level folders require developer approval first.

## Test structure (HARD)

Every project built from this template uses this exact test layout. Gate 4 fails any change whose test files break any rule below.

```
test/
├── main_spec.rs           ← test crate root: declares every module below + lifecycle tests
├── app_spec.rs            ← HTTP: router, envelope, global errors, not-found, health
├── setup.rs               ← self-contained test env (env defaults, tracing, test config)
├── helpers.rs             ← fixtures, factories, request builders, mocks (no assertions)
├── configs/               ← mod.rs + env_spec.rs, database_spec.rs, …
├── database/  events/  queues/
├── modules/<name>/        ← mod.rs + service_spec.rs, repository_spec.rs, handlers_spec.rs, …
├── shared/                ← mirrors src/shared
└── e2e/                   ← main.rs (e2e crate root), helpers.rs, <area>_e2e_spec.rs
```

`Cargo.toml`:

```toml
[package]
autotests = false

[[test]]
name = "spec"
path = "test/main_spec.rs"

[[test]]
name = "e2e"
path = "test/e2e/main.rs"
```

Source → spec mapping:

```
src/main.rs + src/app.rs (lifecycle)      → test/main_spec.rs
src/configs/env.rs                        → test/configs/env_spec.rs
src/modules/identity/service.rs           → test/modules/identity/service_spec.rs
src/shared/outbox/sweeper.rs              → test/shared/outbox/sweeper_spec.rs
```

1. **One location only.** Every test lives under `test/`. No `#[cfg(test)] mod tests`
   inside `src/`, no Cargo-default `tests/` folder, no second test folder.
2. **Fixed root files — nothing else at the root.** `main_spec.rs` is the test crate root
   (it declares `mod setup; mod helpers; mod app_spec; mod configs; mod modules; …`) and
   holds lifecycle tests only: config load, startup, graceful shutdown. `app_spec.rs`
   covers HTTP-level behaviour only, driving `build_app()` with `tower::ServiceExt::oneshot`.
   `setup.rs` makes the suite self-contained: test env defaults (`APP_ENV=test`, 32-char
   secrets, test DB/Redis URLs), tracing to the test writer, provider stubs — no developer
   `.env` is ever required. `helpers.rs` holds shared fixtures, factories and request
   builders — no assertions. Besides these four, the root holds only mirrored folders and `e2e/`.
3. **Mirror the source tree.** Every other spec sits at the path of the file it tests: same
   folder names, same file stem, plus `_spec.rs`. Each test folder has a `mod.rs` that only
   declares its specs (no tests in `mod.rs`).
4. **One spec per source file.** Moving or renaming a source file moves or renames its spec
   in the same change.
5. **No catch-all spec.** Logic shared across the app is tested at the mirrored path of the
   file that owns it.
6. **Specs test the public API of the `rust_axum_monolith_api` library crate** and import only
   that crate plus `crate::helpers` — never another spec. A private function is tested
   through its public caller; never make something `pub` only for a test without saying
   so in the build report.
7. **End-to-end tests** live only in `test/e2e/` (separate `e2e` test target, `#[ignore]`d
   so `cargo test --test spec` stays fast), named `<area>_e2e_spec.rs`; they start the real
   binary against `testcontainers` Postgres/Redis and call it with `reqwest`.
8. **Runner config follows the folder.** Only the `spec` and `e2e` targets in `Cargo.toml`;
   database specs use `#[sqlx::test(migrations = "migrations")]` so each test gets a fresh
   database. If the config disagrees with this section, fix the config in the same change.
9. **Same tree in every template.** The root names (`main`, `app`, `setup`, `helpers`,
   `e2e/`) are identical across all stacks. Rust's suffix is `_spec.rs`.
10. **Legacy layout is drift, not precedent.** Inline `#[cfg(test)]` modules or a `tests/`
    folder in existing code are drift: new tests follow this section; moving the old ones
    is its own change — surface it to the developer.

## Boundary rules (HARD)

1. Handlers stay thin — extract, validate, delegate, respond. No business logic, no SQL.
2. Business logic lives in `service.rs`; **all SQL lives in `repository.rs`** via
   `sqlx::query!` / `query_as!` (compile-time checked). Never `format!` SQL.
3. No row structs returned to the client — map to `dto.rs` response types inside the envelope.
4. Modules never call another module's `repository.rs` or `service.rs`; cross-module
   communication goes through Kafka events or shared providers.
5. Module routers are nested in `routes.rs` under `/api/v1`.
6. Shared state is `AppState` (cloned `Arc`s: `PgPool`, Redis pool, providers, `Config`);
   no global mutable statics (`lazy_static` / `static mut`).
7. Multi-write operations run inside one `sqlx::Transaction`; the outbox row is written in
   the same transaction.
8. No `unwrap()` / `expect()` outside `main.rs` and tests; errors propagate with `?` into
   `AppError`.

## Cross-cutting invariants

- **Config validated at boot** (`configs/env.rs`); invalid config → log the field and exit 1.
- **Secrets ≥ 32 chars** (JWT access/refresh) — enforced at load.
- **Migrations** forward-only and idempotent; UUID v7 primary keys (`uuid` crate, generated
  in Rust); `TIMESTAMPTZ` timestamps; soft deletes via `deleted_at`.
- **Graceful shutdown**: `axum::serve(...).with_graceful_shutdown` on SIGTERM/SIGINT, then
  stop the outbox sweeper and consumers, close the pool — 15 s force-exit guard.
- **Health endpoints**: `/health` + `/health/live`, `/health/ready` (probes Postgres,
  Redis, Kafka, RabbitMQ; 503 if any is down).
- **Response envelope** (`shared/response.rs`):
  - success: `{ "success": true, "data": …, "meta"?: … }`
  - error: `{ "success": false, "error": { "code", "message", "fields"? } }`
  - paginated: `data` is the items array, `meta: { page, limit, total, totalPages }`
- All user-facing strings go through `shared/i18n`.
- **Docker networking**: full stack (`docker-compose.dev.yml`) or infra-only
  (`docker-compose.images.yml`). All containers share one named network; in Docker the app
  reaches infra by Compose service name (`postgres:5432`, `redis:6379`, `kafka:9092`,
  `rabbitmq:5672`), never `localhost`. Host-run uses `localhost` + published ports.
  `.env.example` documents both.

## Decisions log

Locked decisions agents must not re-litigate.

- **SQLx over an ORM** — compile-time checked SQL in repositories; no Diesel/SeaORM.
- **Transactional outbox for events** — publishers write `domain_events` in the caller's
  transaction; a sweeper publishes to Kafka.
- **Modular monolith** — one binary, domain modules isolated by folder + event boundaries.
- **Library + thin binary** — `src/lib.rs` is what tests import; `main.rs` only wires.
- **Tests in `test/`, not inline** — the cross-template layout wins over Rust's inline
  `#[cfg(test)]` convention, so every stack reads the same.
- **Service-name hosts inside Docker** — never `localhost` from inside a container.
