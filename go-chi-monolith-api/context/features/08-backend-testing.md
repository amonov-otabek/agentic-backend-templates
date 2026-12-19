# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: todo
- Depends on: FEAT-01 … FEAT-07 (every module that gets tested)
- App: `go-chi-monolith-api`
- Contract: not needed (test suite)

> Source of truth for the test suite. Build it with "build FEAT-08"; `/review 08` records what works.

## Goal

A self-contained, fast test suite in `test/` covering every module, plus an e2e suite against real
infrastructure in containers, wired into CI.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `test/` follows `context/architecture.md` → Test structure exactly: root `main_test.go`, `app_test.go`, `setup.go`, `helpers.go`, mirrored folders, and `e2e/`; no `_test.go` file anywhere under `internal/` or `cmd/`.
- [ ] `setup.go` makes the suite self-contained: `go test ./test/...` passes on a clean checkout with no `.env`.
- [ ] Every module has service tests (dependencies mocked with `go.uber.org/mock`) and repository tests against a `testcontainers-go` Postgres.
- [ ] `app_test.go` covers the envelope, the 404 envelope, validation errors with `fields`, auth failures (401/403) and health via `httptest`.
- [ ] E2E (`go test -tags e2e ./test/e2e/...`) runs the real server against `testcontainers-go` Postgres + Redis: sign-up → sign-in → profile, payment webhook settlement, notification feed.
- [ ] Coverage measured with `go test -coverpkg=./internal/... ./test/...` (target ≥ 80% on `internal/modules`); the number is in the report.
- [ ] CI runs `golangci-lint`, `go vet`, build, `go test ./test/...`, `govulncheck` on every push; tests run with `-race`.
- [ ] `golangci-lint run`, `go vet ./...`, `go build ./...`, and `go test ./test/...` pass.

## Contract

See `context/architecture.md` → Test structure.

## Notes

None.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
