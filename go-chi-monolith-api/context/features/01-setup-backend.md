# Feature 01 — Backend Setup & Scaffold

- Feature ID: FEAT-01
- Status: todo
- Depends on: none (the foundation — every other feature depends on it)
- App: `go-chi-monolith-api`
- Contract: not needed (project scaffold — health endpoints only)

> Source of truth for the project scaffold. Build it with "build FEAT-01"; `/review 01` records what works.
> No module feature may start until this feature builds and boots green.

## Goal

Stand up the API as a runnable chi modular monolith: validated config, PostgreSQL with
goose migrations and sqlc, Redis / Kafka / RabbitMQ wired, health endpoints, the envelope
and shared middleware in place, and a clean `go build` + boot. This is the first thing
proven runnable — not a domain module.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `go build ./...` succeeds on the Go version in `go.mod`; `go.sum` is committed; `govulncheck ./...` reports no known vulnerabilities.
- [ ] `.env.example` lists every key with placeholders; `.env` is gitignored; `internal/configs` parses a typed `Config` (`caarlos0/env`) and exits with a clear message on a missing or invalid key (secrets < 32 chars rejected).
- [ ] `docker compose -f docker/compose/docker-compose.images.yml up` brings up Postgres + Redis + Kafka + RabbitMQ on one named network; `.env.example` documents service-name and `localhost` hosts.
- [ ] `goose up` applies all migrations on a fresh database and is a no-op on re-run; `sqlc generate` runs clean and the generated code is committed.
- [ ] A `Deps` struct holds the pgx pool, Redis client, Kafka client, RabbitMQ channel and providers; all connect on boot.
- [ ] `go run ./cmd/api` boots; `GET /health` → 200; `GET /health/ready` → 200 with every dependency up, 503 if one is down.
- [ ] The envelope (`internal/shared/response`), `apperr` with error codes, request-id + slog logging + recoverer + CORS + timeout + body-limit middleware are in place; unknown routes return the 404 envelope.
- [ ] Swagger UI renders at `/api/docs` from `swag`; `internal/routes` mounts module routers under `/api/v1`.
- [ ] The outbox (`domain_events`) + sweeper and `processed_events` exist; the sweeper publishes pending rows to Kafka.
- [ ] Graceful shutdown on SIGTERM (`signal.NotifyContext`) drains HTTP, stops the sweeper and consumers, closes the pool within the 15 s guard.
- [ ] The `test/` harness exists (`main_test.go`, `app_test.go`, `setup.go`, `helpers.go`) and `go test ./test/...` passes on a clean checkout.
- [ ] `golangci-lint run`, `go vet ./...`, `go build ./...`, and `go test ./test/...` pass; the Docker image builds (distroless static).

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
