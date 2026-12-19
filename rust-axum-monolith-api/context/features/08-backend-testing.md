# Feature 08 — Backend Testing

- Feature ID: FEAT-08
- Status: todo
- Depends on: FEAT-01 … FEAT-07 (every module that gets tested)
- App: `rust-axum-monolith-api`
- Contract: not needed (test suite)

> Source of truth for the test suite. Build it with "build FEAT-08"; `/review 08` records what works.

## Goal

A self-contained, fast test suite in `test/` covering every module, plus an e2e suite against real
infrastructure in containers, wired into CI.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] `test/` follows `context/architecture.md` → Test structure exactly: root `main_spec.rs`, `app_spec.rs`, `setup.rs`, `helpers.rs`, mirrored folders with `mod.rs`, and `e2e/`; no inline `#[cfg(test)]` and no `tests/` folder anywhere.
- [ ] `setup.rs` makes the suite self-contained: `cargo test --test spec` passes on a clean checkout with no `.env`.
- [ ] Every module has service specs (providers mocked with `mockall`) and repository specs on `#[sqlx::test]` databases.
- [ ] `app_spec.rs` covers the envelope, the 404 envelope, validation errors with `fields`, auth failures (401/403) and health.
- [ ] E2E (`cargo test --test e2e -- --ignored`) runs the real binary against `testcontainers` Postgres + Redis: sign-up → sign-in → profile, payment webhook settlement, notification feed.
- [ ] Coverage measured with `cargo llvm-cov --test spec` (target ≥ 80% lines on `src/modules`); the number is in the report.
- [ ] CI runs fmt, clippy, build, `cargo test --test spec`, `cargo deny check` on every push.
- [ ] fmt, clippy (`-D warnings`), `cargo build --release`, and `cargo test --test spec` pass.

## Contract

See `context/architecture.md` → Test structure.

## Notes

None.

## Implementation home

Per `context/architecture.md` § Folder structure; specs at the mirrored path in `test/`
(§ Test structure).

## Check log

<!-- Written by /review. Leave empty. -->
