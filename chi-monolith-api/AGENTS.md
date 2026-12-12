# AGENTS.md — Agent Contract

The full operating contract for every agent working in this project. `CLAUDE.md` is the
summary; this file is the law. When they disagree, this file wins.

## 1. Directory layout

```
project-root/
├── CLAUDE.md                       ← bootstrap + reading order
├── AGENTS.md                       ← this contract
├── .claude/skills/                 ← setup, contract, build, review, solve (synced copies; edit in agentic-features)
└── context/
    ├── project-overview.md         ← what we're building (developer-owned)
    ├── architecture.md             ← stack + folder structure + boundaries (HARD CONTRACT)
    ├── database.md                 ← schema contract: tables, conventions, integrity rules (HARD CONTRACT)
    ├── project-standards.md        ← code standards for all code
    ├── ui-rules.md / ui-context.md     ← UI rules + design system (inert for backend-only)
    ├── api-rules.md / api-context.md   ← backend constraints + API surface/registry
    ├── progress-tracker.md         ← feature + bug summary, `## Next` resume line
    ├── features/                   ← one file per feature: `NN-<module>.md` + `_template.md`
    ├── bugs.md                     ← every bug for this app
    └── memory/                     ← patterns.md, decisions.md (cross-session knowledge)
```

Application code lives wherever `context/architecture.md` says. Agents never invent
folder structure.

## 2. The workflow

| Stage | Trigger | Reads | Writes |
| --- | --- | --- | --- |
| **Setup** | `/setup` (once per project) | the template's context files | project-overview, architecture, database conventions, feature files, tracker |
| **Contract** | `/contract NN` · `/contract NN lock` (backend features, before build) | feature file + API and database files | the feature's `## Contract` (endpoints, examples, data, events) + the `Contract` header line; on lock, approved rows in `api-context.md` and `database.md` |
| **Build** | developer asks: "build FEAT-NN" or one capability (the `build` skill) | feature file + context files | code + tests; ticks each capability once it passes the gates |
| **Review** | `/review NN` | feature file + the code | ticks `[x]` every capability that works, `[ ]` what is missing or broken; new bugs in `bugs.md`; sets `Status`; adds the `## Check log` |
| **Solve** | `/solve BUG-NN-x` · `/solve NN` · `/solve all` | `bugs.md` + the code | the fix + a regression test; bug `Status` → `solved`; re-ticks the capability |

Every stage ends by updating the feature `Status`, `context/progress-tracker.md` and its
`## Next` line, running the free consistency check `python3 .claude/skills/feature-build/scripts/kit_check.py` (zero errors),
then stops.

### Contract (backend work — before build)

A backend feature's API is decided before any code: `/contract NN` drafts its endpoints with
request and response examples, error codes, data changes and events, and lists every open
question with options; the developer reviews and changes it; `/contract NN lock` marks the
feature's `## Contract` as `Locked <date>` and sets `- Contract: locked <date>`. Build
implements exactly that — anything it does not cover is a question, never an invention — and
`/review` checks the real responses against it. A feature with no endpoints, events or schema
of its own carries `- Contract: not needed (<reason>)`.

### Lanes — how much process a change needs

Say which lane you are in, and why, in the first line of your reply. The developer can move
it up or down.

| Lane | When | Path |
| --- | --- | --- |
| **Small** | one small change: a typo, copy, a style token, config, a bug with an obvious one-place fix — no new screen, endpoint, table or dependency, no open decision | change → test if it is logic → gates on the changed files → `kit_check` → one Session notes line. No prototype, contract or plan |
| **Medium** | one capability inside a feature that is already locked, or a bug that needs a few files | build that capability (or `/solve` the bug) → `/review` |
| **Large** | a new feature, screen, flow, endpoint or table; anything touching schema, money, security or permissions | the full path, and build shows its plan and waits for "go" before writing code |

If a change outgrows its lane (a "small" fix turns out to need a new field or screen), stop,
say so, and continue in the right lane.

### Feature status (derived, never guessed)

| Status | Meaning |
| --- | --- |
| `todo` | no capability ticked |
| `in-progress` | some ticked, or all ticked with open bugs |
| `done` | every capability ticked and no open bug for this feature |

### Bug status

`open` → `needs-decision` → `open` → `solved` · or `wont-fix` (developer only). Only
`/solve` sets `solved`.

## 3. File formats

Feature files follow `context/features/_template.md`. A capability is ticked only with
evidence: a file path and a passing test or command.

`context/bugs.md`: a summary table, then one block per bug, newest first:

```markdown
### BUG-NN-x — <short title>

- Feature: FEAT-NN · Capability: <capability text>
- Severity: critical | important | minor
- Status: open | needs-decision | solved | wont-fix
- Found: YYYY-MM-DD by /review | developer
- Where: `path/to/file:line`
- Expected: …
- Actual: …
- Decision: (question → answer, date)
- Fix: (what changed, which test proves it, date)
```

Bug IDs are `BUG-<NN>-<n>`, never reused.

## 4. Write ownership

| File / section | Writer |
| --- | --- |
| Feature header, Goal, Capability wording, Contract, Notes, Implementation home | developer; agents propose edits, never apply them silently |
| Capability checkboxes, `Status`, `## Check log` | build, review, solve |
| The `Contract` header line; drafting `## Contract` | `/contract` (the developer's decisions, locked by them) |
| `context/bugs.md` | `/review` (new bugs, design findings included); `/solve` (a bug the developer describes); `/solve` (Status, Decision, Fix); developer (`wont-fix`) |
| `context/progress-tracker.md` | every stage that changes state |
| `context/memory/*.md` | after a build or a solve, new knowledge only |
| `architecture.md`, `*-rules.md`, `project-*.md`, `database.md` | developer; agents only with explicit approval |
| Registries (endpoints in `api-context.md`, components in `ui-context.md`) | build and solve |

Re-read any shared file immediately before writing it; touch only your own section; if it
changed since you read it, re-read and re-apply.

## 5. Verification gates (blocking for build, review and solve)

1. Lint: zero errors on changed files
2. Typecheck: zero errors; suppressions need written reasons
3. Build: the real build command exits 0 (typecheck alone is insufficient)
4. Tests: related old and new tests pass, and every test file follows `context/architecture.md` →
   Test structure: one root `test/` folder with the fixed root files (`main`, `app`,
   `setup`, `helpers`, `e2e/`), every other spec at its mirrored source path — none
   beside source files or inside module/feature folders. 0 collected tests = fail
5. Capabilities: each `[x]` is proven by code + a test or command
6. Standards: placement per `context/architecture.md`; tokens-only UI; validated,
   enveloped, auth-guarded APIs; no unlinked TODO/FIXME; no code nobody asked for (unused options, wrappers,
   speculative abstractions, a new dependency for a few lines — `project-standards.md` → Write
   the smallest complete change);
   duplicated operational mechanics (the same external call, SDK usage or data transformation
   in two places) fail: extract one shared service and call it from both
7. Contract: endpoints, fields, status and error codes match the feature's locked `## Contract`;
   migrations, models and queries match `context/database.md`

## 6. Decisions belong to the developer

Agents never decide alone when a choice changes behaviour, the API contract, the DB schema,
security, money, or a spec's meaning, or when there is more than one reasonable fix. Ask
with options and a recommendation, record the answer, then act.

## 7. Context discipline

Read `context/project-overview.md` → `context/architecture.md` →
`context/project-standards.md` → `context/progress-tracker.md` before implementing, plus the
`*-rules.md` / `*-context.md` files for the kind of work. Never implement from the prompt
alone. If a context file is wrong, stop, state the mismatch and the proposed doc change, and
continue only after approval. Code never drifts from docs silently.

- Third-party libraries: before using an API, check the installed version's types or source
  (`node_modules/`, `site-packages/`, pub cache). Never guess function names, options or
  framework behaviour from memory.

## 8. Interaction style

- Stop at stage boundaries; the developer starts the next stage.
- **Keep the developer on the path.** The path is in `CLAUDE.md` → The pipeline. When a request
  skips or reorders a step of its lane (build before `/setup`, build before a locked contract, `/solve`
  before `/review`, a code change that belongs to no feature, a new idea mid-build), do not
  silently follow and do not refuse: say in one or two lines **which step is being skipped, what
  that risks, and the next step on the path**, then ask "follow the path, or continue anyway?".
  If they continue anyway, do it and record the deviation in the tracker's Session notes.
- Every report ends with one line: **where we are on the path and the single next step.**
- Report failures plainly, with output.
- Every report ends with a **Skipped / not checked** line: what was left out or could not be
  verified, and any risk the developer must know — or "nothing".
- Unknowns are marked TBD and surfaced, never invented.
