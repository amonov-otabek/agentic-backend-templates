# Architecture Context

HARD CONTRACT: file placement, stack choices, and boundary rules here are
non-negotiable for agents — the gates reject violations. This is the planned
foundation for the `go-chi-monolith-api` template; keep it locked.

## Stack

| Layer            | Technology                                                        | Role |
| ---------------- | ----------------------------------------------------------------- | ---- |
| Language         | Go 1.24+ (version pinned in `go.mod` `go` + `toolchain` lines)    | all source |
| Router           | `go-chi/chi/v5` on `net/http` + chi middleware                    | HTTP API |
| Database         | PostgreSQL 16 via `jackc/pgx/v5` (`pgxpool`)                      | persistence |
| Queries          | **sqlc** — SQL in `queries.sql` per module → typed Go code        | data access |
| Migrations       | `pressly/goose` — numbered, forward-only `.sql` files              | schema |
| Cache / sessions | Redis 7 via `redis/go-redis/v9`                                   | cache, rate-limit store |
| Events           | Kafka via `twmb/franz-go` + transactional outbox                  | async domain events |
| Job queue        | RabbitMQ via `rabbitmq/amqp091-go`; cron via `robfig/cron/v3`     | background work |
| Realtime         | `coder/websocket`, JWT-authed upgrade                             | push to clients |
| Validation       | `go-playground/validator/v10` struct tags via `validate.Decode`   | input validation |
| Config           | `caarlos0/env/v11` into a typed `Config` (+ `joho/godotenv` in dev) | env |
| Auth             | `golang-jwt/jwt/v5` (access + refresh), `alexedwards/argon2id`, `pquerna/otp` (2FA) | identity |
| Errors           | `internal/shared/apperr` (code + status + message), wrapped with `%w` | error flow |
| Logging          | `log/slog` (JSON handler in prod, text in dev)                    | structured logs |
| API docs         | `swaggo/swag` annotations + `swaggo/http-swagger`                 | `/api/docs` |
| Integrations     | `stripe/stripe-go`, `wneessen/go-mail` (SMTP), Twilio + Telegram via `net/http`, `aws-sdk-go-v2/s3`, `go-pdf/fpdf` | providers |
| Testing          | `testing` + `stretchr/testify` (`require`), `net/http/httptest`, `go.uber.org/mock`, `testcontainers-go` | tests |
| Quality          | `golangci-lint` (gofmt, goimports, govet, staticcheck, errcheck, gosec, revive), `govulncheck` | lint / audit |
| Build            | `go build`; Docker multi-stage → `gcr.io/distroless/static` (CGO off) | binary |

`go.mod` + `go.sum` are committed. Generated code (sqlc, swag, mockgen) is committed and
regenerated with the commands below — never edited by hand.

## Commands

| Action | Command |
| --- | --- |
| Dev server | `go run ./cmd/api` (or `air` for reload) |
| Format check | `gofmt -l . \| (! grep .)` (also enforced by golangci-lint) |
| Lint | `golangci-lint run` |
| Typecheck / vet | `go vet ./...` |
| Build (native gate) | `go build ./...` |
| Tests | `go test -race ./test/...` |
| E2E | `go test -tags e2e ./test/e2e/...` (needs Docker for testcontainers) |
| Migrate | `goose -dir internal/database/migrations postgres "$DATABASE_URL" up` |
| New migration | `goose -dir internal/database/migrations create <name> sql` |
| Generate queries | `sqlc generate` |
| Generate API docs | `swag init -g cmd/api/main.go -o internal/docs` |
| Generate mocks | `go generate ./...` |
| Vulnerability check | `govulncheck ./...` |
| Full dev stack (app + infra) | `docker compose -f docker/compose/docker-compose.dev.yml up` |
| Infra only (no app) | `docker compose -f docker/compose/docker-compose.images.yml up` |

Build, `/review` and `/solve` run exactly these — keep them accurate.

## Folder structure

```
go.mod  go.sum  sqlc.yaml  .golangci.yml
cmd/api/main.go            ← thin: load Config → slog → app.Run(ctx) (graceful shutdown)
internal/
├── app/                   ← deps.go (Deps struct), router.go (BuildRouter), server.go (Run)
├── routes/                ← routes.go: mounts every module router under /api/v1
├── configs/               ← env.go (Config), database.go, redis.go, kafka.go, rabbitmq.go
├── database/              ← pool.go, migrate.go, tx.go; migrations/*.sql (goose)
├── docs/                  ← swag output (generated)
├── events/                ← topics.go, publisher.go (writes outbox), consumer.go
├── queues/                ← names.go, publisher.go, worker.go
├── modules/<name>/        ← one package per domain module (see Module shape)
└── shared/
    ├── middleware/        ← auth, permission, ratelimit, requestid, security headers
    ├── providers/         ← email, sms, storage, stripe, telegram, realtime, cache, cron
    ├── apperr/            ← error codes + AppError
    ├── response/          ← envelope types + JSON writers
    ├── validate/          ← Decode(r, &dst) = JSON decode + validator
    ├── constants/         ← roles, statuses
    ├── i18n/              ← translator + locales (en, ru, uz)
    ├── outbox/            ← outbox store + sweeper
    └── utils/             ← crypto, idempotency, clock

test/                      ← mirrors internal/ (see Test structure)
Dockerfile                 ← builder (golang) → distroless/static runtime
docker/
├── compose/               ← docker-compose.{dev,images,staging,production}.yml
├── environments/          ← postgres.env, redis.env, kafka.env, rabbitmq.env
└── images/                ← postgres/, redis/, kafka/, rabbitmq/, nginx/
```

Module packages are single lowercase words: `modules/identity`, `modules/payment`.

### Module shape (every `internal/modules/<name>/`)

```
module.go       ← func Routes(d *app.Deps) chi.Router; wires handler → service → repository
handler.go      ← thin: decode + validate → call service → response.JSON
service.go      ← business logic; depends on interfaces (Repository, providers), not concrete types
repository.go   ← wraps the sqlc Queries; the only place that touches the database
queries.sql     ← every SQL statement for this module (sqlc input)
store/          ← sqlc output (generated — never edit)
dto.go          ← request/response structs with `json` + `validate` tags
subscriber.go   ← Kafka consumer (optional)
worker.go  jobs.go  webhook.go   ← optional, as needed
```

Every file an agent creates must fit this tree; test files follow **Test structure**
below. New top-level folders require developer approval first.

## Test structure (HARD)

Every project built from this template uses this exact test layout. Gate 4 fails any change whose test files break any rule below.

```
test/
├── main_test.go           ← lifecycle: config load, startup, graceful shutdown
├── app_test.go            ← HTTP: router, envelope, global errors, not-found, health
├── setup.go               ← self-contained test env (package test; init() sets env defaults)
├── helpers.go             ← fixtures, factories, request builders, mocks (no assertions)
├── configs/               ← env_test.go, database_test.go, …
├── database/  events/  queues/
├── modules/<name>/        ← service_test.go, repository_test.go, handler_test.go, …
├── shared/                ← mirrors internal/shared
└── e2e/                   ← helpers.go, <area>_e2e_test.go (build tag `e2e`)
```

Source → spec mapping (the `internal/` prefix is dropped, like `src/` in other stacks):

```
cmd/api/main.go + internal/app/server.go (lifecycle) → test/main_test.go
internal/configs/env.go                               → test/configs/env_test.go
internal/modules/identity/service.go                  → test/modules/identity/service_test.go
internal/shared/outbox/sweeper.go                     → test/shared/outbox/sweeper_test.go
```

1. **One location only.** Every test lives under `test/`. No `_test.go` file anywhere in
   `cmd/` or `internal/`, no second test folder.
2. **Fixed root files — nothing else at the root.** `main_test.go` covers lifecycle only.
   `app_test.go` covers HTTP-level behaviour only, driving `app.BuildRouter(deps)` with
   `httptest`. `setup.go` (package `test`) makes the suite self-contained: its `init()` sets
   test env defaults (`APP_ENV=test`, 32-char secrets, test DB/Redis URLs) — every test
   package imports the root `test` package (for helpers), which runs it, so no developer
   `.env` is ever required. `helpers.go` holds shared fixtures, factories and request
   builders — no assertions. Besides these four, the root holds only mirrored folders and `e2e/`.
3. **Mirror the source tree.** Every other test sits at the path of the file it tests: same
   folder names, same file stem, plus `_test.go` (Go requires this suffix).
4. **One test file per source file.** Moving or renaming a source file moves or renames its
   test in the same change.
5. **No catch-all test.** Logic shared across the app is tested at the mirrored path of the
   file that owns it.
6. **Black-box tests.** Test packages are `package <name>_test` and import only the
   application packages plus the root `test` package — never another test package. An
   unexported function is tested through its exported caller; never export something only
   for a test without saying so in the build report.
7. **End-to-end tests** live only in `test/e2e/`, carry `//go:build e2e`, and are named
   `<area>_e2e_test.go`; they start the real server against `testcontainers-go`
   Postgres/Redis. `test/e2e/` may hold one `helpers.go` of its own.
8. **Runner config follows the folder.** Unit runs: `go test -race ./test/...` (e2e excluded
   by the build tag); coverage with `-coverpkg=./internal/...`. If the config disagrees with
   this section, fix the config in the same change.
9. **Same tree in every template.** The root names (`main`, `app`, `setup`, `helpers`,
   `e2e/`) are identical across all stacks. Go's suffix is `_test.go`.
10. **Legacy layout is drift, not precedent.** `_test.go` files beside source in existing
    code are drift: new tests follow this section; moving the old ones is its own change —
    surface it to the developer.

## Boundary rules (HARD)

1. Handlers stay thin — decode, validate, delegate, respond. No business logic, no SQL.
2. Business logic lives in `service.go`; **all SQL lives in `queries.sql`** (sqlc) and is
   called only from `repository.go`. Never `fmt.Sprintf` SQL.
3. No sqlc row structs returned to the client — map to `dto.go` response types inside the envelope.
4. Modules never import another module's package; cross-module communication goes through
   Kafka events or shared providers.
5. Module routers are mounted in `internal/routes` under `/api/v1`.
6. Dependencies are passed explicitly (`Deps` struct, constructor injection); no package-level
   mutable globals, no `init()` side effects outside `test/setup.go`.
7. Multi-write operations run in one `pgx.Tx` (`database.WithTx`); the outbox row is written
   in the same transaction.
8. Every function that does I/O takes `context.Context` as its first parameter; errors are
   returned and wrapped (`fmt.Errorf("op: %w", err)`), never ignored; no `panic` outside
   `main.go`.

## Cross-cutting invariants

- **Config validated at boot** (`internal/configs`); invalid config → log the field and exit 1.
- **Secrets ≥ 32 chars** (JWT access/refresh) — enforced at load.
- **Migrations** forward-only and idempotent; UUID v7 primary keys (`google/uuid`);
  `TIMESTAMPTZ` timestamps; soft deletes via `deleted_at`.
- **Graceful shutdown**: `signal.NotifyContext` → `server.Shutdown(ctx)`, then stop the
  sweeper and consumers, close the pool — 15 s force-exit guard.
- **Health endpoints**: `/health` + `/health/live`, `/health/ready` (probes Postgres,
  Redis, Kafka, RabbitMQ; 503 if any is down).
- **Response envelope** (`internal/shared/response`):
  - success: `{ "success": true, "data": …, "meta"?: … }`
  - error: `{ "success": false, "error": { "code", "message", "fields"? } }`
  - paginated: `data` is the items array, `meta: { page, limit, total, totalPages }`
- All user-facing strings go through `internal/shared/i18n`.
- **Docker networking**: full stack (`docker-compose.dev.yml`) or infra-only
  (`docker-compose.images.yml`). All containers share one named network; in Docker the app
  reaches infra by Compose service name (`postgres:5432`, `redis:6379`, `kafka:9092`,
  `rabbitmq:5672`), never `localhost`. Host-run uses `localhost` + published ports.
  `.env.example` documents both.

## Decisions log

Locked decisions agents must not re-litigate.

- **sqlc over an ORM** — explicit SQL, generated typed code; no GORM/ent.
- **chi over a framework** — plain `net/http` handlers; middleware is standard `func(http.Handler) http.Handler`.
- **Transactional outbox for events** — publishers write `domain_events` in the caller's
  transaction; a sweeper publishes to Kafka.
- **Modular monolith** — one binary, domain modules isolated by package + event boundaries.
- **Tests in `test/`, black-box** — the cross-template layout wins over Go's beside-source
  convention, so every stack reads the same.
- **Service-name hosts inside Docker** — never `localhost` from inside a container.
