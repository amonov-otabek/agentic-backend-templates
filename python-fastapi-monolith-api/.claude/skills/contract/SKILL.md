---
name: contract
description: Decide a backend feature's API contract before any code. Use when the developer runs /contract NN (draft the endpoints, request and response examples, error codes, data changes and events for feature NN, with open questions as options) or /contract NN lock (write the agreed contract into the feature file so build can start). Also use when the developer asks to build a backend feature whose Contract line is still pending. Never writes application code.
argument-hint: "NN | NN lock"
---

# Contract

A checklist line like "POST /payments creates an intent" hides a dozen decisions: field names,
which role may call it, what a duplicate returns, which errors exist. Decided in code, they are
decided by accident. This stage decides them on one page first: the developer reads concrete
requests and responses, changes what is wrong, and only then is it locked for `build`. You
never write application code here and never settle an open question alone.

Arguments: `$ARGUMENTS` — `NN` (draft / revise) or `NN lock`.

## 1. `/contract NN` — draft

1. Read the feature file (Goal, Capabilities, the existing `## Contract` and Notes),
   `context/api-context.md` (envelope, auth model, pagination, error codes, the endpoint
   registry — reuse before adding), `context/api-rules.md`, `context/database.md`,
   `context/ai-rules.md` if present, and the contracts of the features this one depends on.
   If a client project's locked `## Screens & flows` is provided, read which data each screen
   needs — the contract must serve those screens.
2. Draft, in the feature file's `## Contract` section (keep what the developer already wrote
   there; restructure, do not delete):

```markdown
## Contract

Draft YYYY-MM-DD — in review

### Endpoints

| Method | Path | Auth / role | Request | Success | Errors |
| --- | --- | --- | --- | --- | --- |
| POST | /api/v1/payments | user (own) | body: amount_minor, currency, idempotency_key | 201 payment | 400 VALIDATION_ERROR · 409 DUPLICATE_REQUEST · 422 CURRENCY_NOT_SUPPORTED |

### Examples

One request and one success response per endpoint, plus one error response per distinct
error shape — real field names and realistic values, in the project's envelope.

### Data

Tables and columns this feature adds or changes (type, null, default, index, constraint) —
as a diff against `context/database.md`. State transitions for any status column.

### Events and side effects

Events emitted and consumed (name, payload fields), emails / jobs / webhooks triggered,
idempotency and ordering rules.

### Open questions

- <question> — A: <option> · B: <option> — recommend <A|B> because <reason>
```

3. Rules for the draft:
   - Follow the envelope, pagination, auth and error-code conventions exactly; a new error
     code or a deviation is an open question, not a quiet addition.
   - Every list endpoint has pagination and its filters named; every write names who may call
     it and what happens on a repeat (idempotency) and on a concurrent change.
   - Every capability line maps to at least one endpoint, event or job — list any that do
     not, and any endpoint no capability asks for.
   - Anything touching money, permissions, personal data or deletion is always an open
     question with options, even if the feature file seems to imply an answer.
   - If the stack generates OpenAPI from code (FastAPI, NestJS, utoipa, swag, zod-openapi), do
     not hand-write a separate spec file: this section is the contract until the code exists,
     and `/review` compares the generated document with it afterwards.
4. Set the header to `- Contract: in review`. In chat, show the endpoint table, two or three
   of the most telling examples, and the open questions — asked as `AGENTS.md` §6 → How to ask
   says (one at a time, at most five, recommended option first), each answer written into the
   section as it is given. End with: "change anything here or
   in the file, answer the questions, then run `/contract NN lock`". Stop.

Revisions: the developer may edit the section by hand — re-read it before changing anything
and keep their edits.

## 2. `/contract NN lock`

1. Re-read the section as it is now. Every open question needs an answer; unanswered → ask,
   do not lock.
2. Replace the draft line with `Locked YYYY-MM-DD`, move answered questions to
   `### Decisions` (`question → answer (date)`), remove the Open questions heading.
3. Set the header to `- Contract: locked YYYY-MM-DD`.
4. Propose — and apply only what the developer approves, since these files are theirs:
   - `context/database.md`: the tables and columns from `### Data`;
   - `context/api-context.md`: registry rows for the endpoints, marked `planned`, and any new
     error code;
   - `## Capabilities`: added, changed or removed lines so the checklist matches the contract
     (then fix the tracker count).
5. Run `python3 .claude/skills/feature-build/scripts/kit_check.py --feature NN`, update
   `context/progress-tracker.md` (`## Next`: `build FEAT-NN`), run the forge sync
   (`python3 .claude/skills/feature-build/scripts/forge_sync.py`), report, stop.

## Other contract kinds

The steps are the same; only what the `## Contract` section lists changes. The template's
`context/architecture.md` says which kind it is.

- **MCP server** — the contract is the tool surface, because a model reads it instead of a
  developer. Replace `### Endpoints` with `### Tools` (name, one-line purpose, description text
  exactly as the model will see it, input schema with every field described, output shape,
  read-only or write, which backend endpoint it calls, who may call it), plus `### Resources`
  and `### Prompts` when the feature has them. Every write tool states its confirmation step
  and its audit entry. Every tool states how the tenant is taken from the token — never from
  an argument. Registry: the tool registry in `context/api-context.md`.
- **Smart contract** — the contract is the on-chain interface. Replace `### Endpoints` with
  `### Functions` (signature, who may call it, state it changes, events emitted, custom errors
  it reverts with), and add `### Roles`, `### Invariants` (statements that must hold after
  every call — each one becomes an invariant test) and `### Storage` (a diff against
  `context/storage.md`; for an upgradeable contract, append-only). Value flows (who can move
  funds, under which condition) are listed explicitly. After a mainnet deploy the lock is
  final: a change is a new version or an upgrade the developer approves, never an edit.

## Rules

- A feature with no endpoints, events or schema of its own (project setup, test suite) gets
  `- Contract: not needed (<reason>)` — the developer confirms.
- After lock, a change to an endpoint, field, error or table goes back through this skill
  (set `in review`, change, lock again) — never by changing code first. Clients may already
  depend on it.
- Cost: draft once per feature; revise only what the developer points at.
