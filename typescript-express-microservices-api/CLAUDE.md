# typescript-express-microservices-api — Build Kit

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
| `/setup` | once per project: asks you questions and fills the context files, design direction and feature list |
| `/adopt` | once, instead of `/setup`, for code that already exists (also a Spec Kit project): imports its specs into feature files, records the structure you want, and turns the gap into reviewable work — never touches the code |
| `/contract NN` → `/contract NN lock` | backend features, before build: drafts endpoints with request / response examples, errors, data and events; you decide; lock makes it the contract |
| _"build FEAT-NN"_ | builds the unticked capabilities, ticks each one when its gates pass |
| `/review NN` | checks every capability of FEAT-NN (ticks `[x]` only what really works) and writes each bug into `context/bugs.md` |
| `/solve BUG-NN-x` · `NN` · `all` · `"<what is wrong>"` | fixes open bugs one by one (a bug you describe is recorded first), asks the developer on decisions, marks them `solved` |

The skills live in `.claude/skills/` (synced from `agentic-features` — edit them there and run
its `scripts/sync_skills.py`; never edit these copies): `setup`, `adopt`, `contract`, `build`, `review` and `solve`.

## Hard rules

- Fill `context/project-overview.md` and `context/architecture.md` before the first build
  (`/setup` walks you through it). Agents never guess the stack.
- Backend: decide before code. Every feature with endpoints is drafted and locked
  (`/contract NN` → `/contract NN lock`) before it is built. Agents never invent an endpoint, a
  field or an error code.
- Right-size the process: say the lane first — Small (just do it), Medium (build → review) or
  Large (full path, plan approved before code) — `AGENTS.md` → Lanes.
- Write the smallest complete change: reuse before writing, no code nobody asked for, never
  cut validation, error handling, security or accessibility. End every report with what was
  skipped or not checked.
- Multi-agent mode is optional (`AGENTS.md` → Multi-agent mode; subagents in `.claude/agents/`):
  the main session orchestrates, `searcher` finds, `performer` builds one capability, `lead` runs
  a batch group. Only the orchestrator writes tracked state; plan approved before any spawn.
- Keep the developer on the path: when a request skips or reorders a step, say which step is
  skipped, what it risks and the next step on the path, then let them choose. Every report ends
  with where we are and the next step.
- No stage auto-advances into the next. Each is started by the developer and ends with a report.
- After every change: update the capability checkbox, the feature `Status`, the bug
  `Status`, and `context/progress-tracker.md`. The next session resumes from files, not chat.
- Decisions that change behaviour, contract, schema, security or money are the developer's.
  Ask with options and a recommendation; never choose alone.
- Manual edits by the developer are a feature, not an error. If files contradict tracked
  state, surface the drift and ask. Never silently overwrite.
- Same problem after one corrective attempt: stop and diagnose before touching code again.
- Every stage ends with `python3 .claude/skills/feature-build/scripts/kit_check.py` at zero errors — it catches
  status, tracker, bug and test-placement drift for free.
- See where everything stands: `python3 .claude/skills/feature-build/scripts/kit_check.py --status`
  lists every feature's place on the path and its next step. With `FORGE_URL`, `FORGE_REPO` and
  `FORGE_TOKEN` set, `forge_sync.py` mirrors features and bugs to Forgejo / Gitea issues.
- Ask one question at a time, with options and a recommended answer; record every answer in a file.
- Verification scope: run checks on changed files and directly related tests only; one heavy
  check at a time (lint, typecheck, tests); full suite only when shared config changes or
  before a release.
