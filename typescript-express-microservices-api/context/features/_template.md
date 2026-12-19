# Feature NN — <Title>

<!-- Copy this file to NN-<module>.md (e.g. 03-billing.md), zero-padded NN matching FEAT-NN.
     Write the Goal and the capabilities (all [ ]), then build it or run /review NN. -->

- Feature ID: FEAT-NN
- Status: todo
- Depends on: FEAT-MM | none
- App: `typescript-express-microservices-api`
- Contract: pending
- Out of scope: anything ambiguous you explicitly do NOT want built (and which feature owns it)

## Goal

One or two sentences: who can do what when this feature is done.

## Capabilities

`[x]` = available in this app (checked by `/review`). `[ ]` = not available yet.

- [ ] Capability name (`METHOD /path`) — what proves it works
- [ ] Another capability — one line each, small enough to build and test on its own

## Contract

Endpoints with method, path and status codes; tables and columns (from
`context/database.md`); error codes; events and queued jobs.

## Notes

Rules and edge cases that remove guesswork: validation, permissions (role), statuses,
money, what must never happen.

## Implementation home

Where the code lives, per `context/architecture.md` (module folder, files, test files).

## Check log

<!-- Written by /review. Leave empty. -->
