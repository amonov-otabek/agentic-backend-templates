# Project Standards

Implementation rules for all code in `rust-axum-monolith-api`. Backend-only project — UI rules
do not apply. Treat as locked.

## Engineering mindset

1. **Think first** — read the feature file and relevant context before writing code.
2. **Scope is sacred** — build what the capability says; nothing more, nothing less.
3. **Every change is verifiable** — if it can't be tested or observed, it isn't done.
4. **Clean over clever** — boring, readable code wins; no macro magic where a function works.
5. **One thing at a time** — never mix refactoring with feature work.
6. **Failures are expected** — errors are values (`Result`), handled as first-class flow.
7. **Fix root causes** — never patch symptoms or wrap broken code.

## Write the smallest complete change

Adapted from Ponytail by DietrichGebert (MIT) — https://github.com/DietrichGebert/ponytail.

Before writing, list every place the change must reach (callers, tests, fixtures, config,
exports). Then take the first option that fully works:

1. Does it need to exist? Skip features, options and flexibility nobody asked for — and name
   what you skipped in one line.
2. Already in this codebase (a helper, component, service, pattern)? Use it the way the
   surrounding code does.
3. The standard library or a platform feature? Use it — unless the project has its own.
4. An installed dependency? Use it. Never add a dependency for a few lines.
5. Otherwise: the minimum code that works — no wrapper, abstraction, config or "for later"
   code nobody asked for. Deleting beats adding.

Be lazy about the solution, never about the change itself. **Never cut:** validation at trust
boundaries, error handling that prevents data loss, security, accessibility, tests for
non-trivial logic, anything the developer asked for.

A known limit taken on purpose gets one comment where it lives:
`shortcut: <the limit>, <when to upgrade>` (e.g. `// shortcut: no rate limit, add before public
launch`). `kit_check.py --debt` lists them all.

## Rust

- Edition 2024, stable toolchain pinned in `rust-toolchain.toml`.
- `cargo clippy -- -D warnings` clean; `#![deny(unsafe_code)]` in `lib.rs`. Any `#[allow(...)]`
  carries a comment saying why.
- No `unwrap()` / `expect()` / `panic!` outside `main.rs` and tests — propagate with `?`.
- Errors: one `AppError` enum (`thiserror`) per crate with `ErrorCode`; `anyhow` only in `main.rs`.
- Ownership over cloning: borrow (`&str`, `&[T]`) in function signatures; clone `Arc` handles,
  not data.
- Types say what values mean: newtypes for ids and money (`UserId(Uuid)`, `Money { minor: i64,
  currency }`); enums for statuses (`#[derive(sqlx::Type)]`), never stringly-typed.
- Public items in `lib.rs` modules get a one-line doc comment.
- Async: never block the runtime — CPU-heavy or blocking work (PDF render, argon2) goes
  through `tokio::task::spawn_blocking`.

## Layered module rules

- **Handlers** (`handlers.rs`): extractors → `ValidatedJson<T>` → call a service → return an
  envelope response. No business logic, no SQL.
- **Services** (`service.rs`): business logic as plain `async fn`s; they orchestrate
  repositories, providers and transactions.
- **Repositories** (`repository.rs`): all SQL via `sqlx::query!` / `query_as!`; functions
  take `impl sqlx::PgExecutor<'_>` so they work inside or outside a transaction.
- **Models** (`models.rs`): `#[derive(sqlx::FromRow)]` row structs — no behaviour.
- **DTOs** (`dto.rs`): `serde` + `validator` + `utoipa::ToSchema`; one struct per input surface.

## Responses & errors

- Every response uses the envelope from `shared/response.rs`; handlers return
  `Result<ApiResponse<T>, AppError>`.
- `AppError` maps to status + `{ code, message, fields? }` in its `IntoResponse`; validation
  errors fill `fields`.
- Never leak internals (SQL, stack, secrets) in responses; log full context with `tracing`
  (`#[instrument(skip(state, password))]`, fields not string interpolation).

## Async wiring

- Multi-write operations run in one `pool.begin()` transaction, committed once.
- Emit domain events through the outbox in the same transaction — never publish to Kafka
  from a service mid-transaction.
- Background loops (sweeper, consumers, workers) take a `CancellationToken` and stop on
  shutdown.

## Database

- `sqlx migrate add <name>` creates migrations; forward-only, idempotent; never edit an
  applied migration.
- UUID v7 PKs; `TIMESTAMPTZ` timestamps; `created_at` / `updated_at` on every table; soft
  delete via `deleted_at` where applicable. Money as `BIGINT` minor units + `currency`.
- After changing a query, run `cargo sqlx prepare` and commit `.sqlx/`.

## Local dev & Docker networking

- Full stack in Docker (`docker/compose/docker-compose.dev.yml`) or infra-only
  (`docker/compose/docker-compose.images.yml`, app on the host with `cargo run`).
- In Docker, reach infra by Compose service name (`postgres`, `redis`, `kafka`, `rabbitmq`) —
  never `localhost`. `.env.example` documents both forms.

## Security

- Secrets only via env (validated at boot); ≥ 32 chars. Never hardcode.
- `argon2` (Argon2id) for passwords; JWT access + refresh with rotation; `totp-rs` for 2FA.
- `tower-http` layers: CORS allowlist, request id, timeout, body limit, security headers.
  Protected routes require the `AuthUser` extractor (+ permission check) — routes are
  protected by default, public ones are listed explicitly in `routes.rs`.
- Stripe/Telegram webhooks read the raw body (`axum::body::Bytes`) for signature checks.
- Never log tokens, passwords or PII; `Debug` on secret-holding structs is redacted
  (`secrecy::SecretString`).

## i18n

- All user-facing strings resolve through `shared/i18n` (en, ru, uz) — no literal message
  text in responses.

## Testing

- **Where tests live (HARD):** every test is under `test/` (`main_spec.rs`, `app_spec.rs`,
  `setup.rs`, `helpers.rs`, `e2e/`), at the path that mirrors its source file — see
  `context/architecture.md` → **Test structure**. No inline `#[cfg(test)]` modules.
- New behaviour ships with a happy-path test plus at least one error case. DB code uses
  `#[sqlx::test]`; HTTP uses `oneshot` on `build_app()`; providers are mocked with `mockall`.
- Pre-existing tests stay green; a change that breaks them is not done.

## Comments, TODOs, dependencies

- Comments explain *why*. No TODO/FIXME/HACK without a linked bug or feature.
- Prefer existing crates; a new one requires developer approval (note it in the build report)
  and must pass `cargo deny check`.
- Before using a crate API, read the installed version's docs or source (`~/.cargo/registry`,
  `cargo doc --open`) — crate APIs change between minor versions.
