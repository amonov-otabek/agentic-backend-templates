# express-microservices-api — Build Kit

Feature-based, supervised build workflow. Each feature has one file with a capability
checklist; agents build what's missing, review what exists, and solve bugs. The developer
stays in control between every stage and makes every real decision.

## Session start (mandatory reading order)

1. `CLAUDE.md` — this file
2. `AGENTS.md` — the full agent contract (workflow, statuses, file formats, ownership, gates)
3. `context/progress-tracker.md` — current feature and bug state, and the `## Next` line
4. `context/project-overview.md` and `context/architecture.md` — what we're building and how
5. `context/memory/patterns.md` + `context/memory/decisions.md` — knowledge from earlier work

Read on demand: `context/api-rules.md` + `context/api-context.md` and `context/database.md` for
backend work; `context/project-standards.md` for all code.

## The pipeline

| Command | What it does |
| --- | --- |
| _"build FEAT-NN"_ | builds the unticked capabilities, ticks each one when its gates pass |
| `/review NN` | checks every capability of FEAT-NN (ticks `[x]` only what really works) and writes each bug into `context/bugs.md` |
| `/solve BUG-NN-x` · `NN` · `all` | fixes open bugs one by one, asks the developer on decisions, marks them `solved` |

The skills live in `.claude/skills/` (copied from `agentic-features`): `review`, `solve`, and the
helpers `qa`, `code-structure`, `code-structure-cleanup`, `source-code-context`,
`grep-loop-review-workflow`.

## Hard rules

- Fill `context/project-overview.md` and `context/architecture.md` before the first build.
  Agents never guess the stack.
- No stage auto-advances into the next. Each is started by the developer and ends with a report.
- After every change: update the capability checkbox, the feature `Status`, the bug
  `Status`, and `context/progress-tracker.md`. The next session resumes from files, not chat.
- Decisions that change behaviour, contract, schema, security or money are the developer's.
  Ask with options and a recommendation; never choose alone.
- Manual edits by the developer are a feature, not an error. If files contradict tracked
  state, surface the drift and ask. Never silently overwrite.
- Same problem after one corrective attempt: stop and diagnose before touching code again.
- Verification scope: run checks on changed files and directly related tests only; one heavy
  check at a time (lint, typecheck, tests); full suite only when shared config changes or
  before a release.
