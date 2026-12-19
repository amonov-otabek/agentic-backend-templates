# Project Standards

Implementation rules for all code in `go-chi-monolith-api`. Backend-only project — UI rules
do not apply. Treat as locked.

## Engineering mindset

1. **Think first** — read the feature file and relevant context before writing code.
2. **Scope is sacred** — build what the capability says; nothing more, nothing less.
3. **Every change is verifiable** — if it can't be tested or observed, it isn't done.
4. **Clean over clever** — boring, readable Go wins; a little copying beats a clever abstraction.
5. **One thing at a time** — never mix refactoring with feature work.
6. **Failures are expected** — errors are values, checked and wrapped where they happen.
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

## Go

- Go version from `go.mod`; `gofmt` + `goimports` formatting; `golangci-lint run` clean.
  Any `//nolint` names the linter and says why.
- Every function doing I/O takes `ctx context.Context` first and respects cancellation.
- Errors: return them, wrap with `fmt.Errorf("<op>: %w", err)`, compare with `errors.Is/As`.
  Never `_ =` an error; never `panic` outside `main.go`.
- Accept interfaces, return structs: services depend on small interfaces defined where they
  are used (`type Repository interface { … }` in `service.go`).
- Types say what values mean: named types for ids and money (`type UserID uuid.UUID`,
  `Money{Minor int64; Currency string}`); typed string constants for statuses.
- No package-level mutable state; no `init()` outside `test/setup.go`.
- Goroutines always have an owner and a stop path (`ctx`, `errgroup`); no fire-and-forget.
- Exported identifiers get a doc comment starting with their name.

## Layered module rules

- **Handlers** (`handler.go`): `validate.Decode(r, &req)` → call a service → `response.JSON` /
  `response.Error`. No business logic, no SQL.
- **Services** (`service.go`): business logic; orchestrate repository interfaces, providers
  and transactions.
- **Repositories** (`repository.go`): wrap the sqlc `store.Queries`; the only code that
  touches the database. Methods accept a `store.DBTX` so they run inside or outside a tx.
- **Queries** (`queries.sql`): every SQL statement, named for sqlc (`-- name: GetUser :one`).
- **DTOs** (`dto.go`): `json` + `validate` tags; one struct per input surface.

## Responses & errors

- Every response uses `internal/shared/response` (`JSON`, `Created`, `NoContent`,
  `Paginated`, `Error`).
- Domain errors are `apperr.AppError{Code, Status, Message, Fields}`; the error middleware maps
  anything else to 500 `INTERNAL` without leaking details.
- Log with `slog` key/value pairs (`slog.String("op", …)`), never string concatenation;
  never log tokens, passwords or PII.

## Async wiring

- Multi-write operations run in `database.WithTx(ctx, pool, func(q *store.Queries) error {…})`.
- Emit domain events through the outbox in the same transaction — never publish to Kafka
  from a service mid-transaction.
- Background loops (sweeper, consumers, workers, cron) run under one `errgroup` tied to the
  shutdown context.

## Database

- `goose create <name> sql`; forward-only, idempotent; never edit an applied migration.
- After changing `queries.sql`, run `sqlc generate` and commit the `store/` output.
- UUID v7 PKs; `TIMESTAMPTZ` timestamps; `created_at` / `updated_at` on every table; soft
  delete via `deleted_at` where applicable. Money as `BIGINT` minor units + `currency`.

## Local dev & Docker networking

- Full stack in Docker (`docker/compose/docker-compose.dev.yml`) or infra-only
  (`docker/compose/docker-compose.images.yml`, app on the host with `go run ./cmd/api`).
- In Docker, reach infra by Compose service name (`postgres`, `redis`, `kafka`, `rabbitmq`) —
  never `localhost`. `.env.example` documents both forms.

## Security

- Secrets only via env (validated at boot); ≥ 32 chars. Never hardcode.
- Argon2id for passwords; JWT access + refresh with rotation; `pquerna/otp` for 2FA.
- Middleware: CORS allowlist, request id, recoverer, timeout, body limit, security headers.
  Routes are protected by default (`auth.Required` on the `/api/v1` group); public routes are
  mounted explicitly outside it.
- Stripe/Telegram webhooks read the raw body bytes for signature checks.
- `gosec` findings are fixed or justified in a `//nolint:gosec // reason` comment.

## i18n

- All user-facing strings resolve through `internal/shared/i18n` (en, ru, uz) — no literal
  message text in responses.

## Testing

- **Where tests live (HARD):** every test is under `test/` (`main_test.go`, `app_test.go`,
  `setup.go`, `helpers.go`, `e2e/`), at the path that mirrors its source file — see
  `context/architecture.md` → **Test structure**. No `_test.go` beside source.
- New behaviour ships with a happy-path test plus at least one error case; table-driven tests
  with `t.Run`; `require` for preconditions. Mocks via `go.uber.org/mock` (generated).
- Tests run with `-race`; pre-existing tests stay green — a change that breaks them is not done.

## Comments, TODOs, dependencies

- Comments explain *why*. No TODO/FIXME/HACK without a linked bug or feature.
- Prefer the standard library, then existing modules; a new module requires developer approval
  (note it in the build report) and a clean `govulncheck`.
- Before using a module API, read the installed version's source or docs
  (`go doc <pkg>.<Symbol>`, `$(go env GOMODCACHE)`) — module APIs change between majors.
