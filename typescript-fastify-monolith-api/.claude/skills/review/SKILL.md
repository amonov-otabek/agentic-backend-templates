---
name: review
description: Check a feature against the code and record every bug in context/bugs.md. Use when the developer runs /review NN or asks to review or check feature NN. Runs the gates, checks every capability in context/features/NN-*.md (ticks [x] what exists and works, unticks what is missing or broken), checks the project standards, writes new bugs into context/bugs.md, sets the feature Status and writes the Check log. Never writes or fixes application code.
argument-hint: NN
---

# /review NN

Answers two questions for one feature: **which capabilities work right now, and what is
wrong?** It ticks `[x]` each capability that has working, tested code, unticks the rest,
and writes every problem into `context/bugs.md`. It writes no application code and fixes
nothing: fixing is `/solve`, and the developer chooses what gets solved.

Run it whenever code appeared: after the agent builds, after the developer writes code, or
to see where a feature stands (with nothing built it reports `0/N`, no bugs).

## 1. Resolve the target

- `NN`: two digits (`1` → `01`). Required; ask if missing.
- Feature file: exactly one match of `context/features/NN-*.md` (never `_template.md`).
  None or several: stop and report.

## 2. Check the spec itself first

Stop and report (change nothing) if:
- the header lacks `Feature ID`, `Status`, `Depends on` or `App`;
- `## Goal` or `## Capabilities` is missing, empty, or still template text.

Warn, but continue, if:
- a `Depends on: FEAT-MM` feature is not `done` in `context/progress-tracker.md`;
- the spec conflicts with the context files (a table not in `database.md`, an endpoint not
  in `api-context.md`, a rule in `*-rules.md` or `project-standards.md`). Conflicts are
  questions for the developer; never edit the spec to resolve them.

## 3. Read

`AGENTS.md` (§2–§5), the whole feature file (`## Contract`, `## Notes`,
`## Implementation home`), `context/architecture.md` (where code lives, the commands, the
test structure), `context/project-standards.md`, the matching `*-rules.md` + `*-context.md`,
`context/database.md` (API) or `context/design.md` (UI), and `context/bugs.md` (to continue
numbering and avoid duplicates).

## 4. Check in three layers

**1. Gates.** Run them and quote failures. Commands come from `architecture.md` § Commands.
Scope: changed files and the tests related to this feature; one heavy check at a time.
Install dependencies first if they are missing. A failing gate is a `critical` bug.
UI features: run the design-lint gate on the feature's UI files —
`python3 .claude/skills/feature-build/scripts/design_lint.py <paths>`. Each error is an
`important` bug. The design judgement itself happens in the browser pass (2b).
AI features (`context/ai-rules.md` exists): run the eval smoke suite (the evals gate) and quote
the scores against the baseline; a regression beyond the tolerance is an `important` bug. Never
run the full suite without the developer's go-ahead — it costs money.

**2. Capabilities — every line, `[ ]` and `[x]`.** Look for evidence following
`Implementation home` and `architecture.md`, and exercise it (run the specific test, call
the endpoint, render the screen):

| Result | Rule |
| --- | --- |
| `[x]` | the code exists **and** is proven: a covering test passes, or a command/request shows it working — and no `critical`/`important` problem was found in it |
| `[ ]` missing | nothing found, a stub, `TODO` — not a bug, just not built |
| `[ ]` broken | the code exists but its proof fails or it misbehaves (wrong behaviour, a missing edge case from `## Notes`, missing validation or error handling) — **file a bug** |

- Never tick on file names alone.
- Never untick a developer's `[x]` without saying why in the Check log.
- A capability with an `open` bug stays `[ ]`; name the bug.

**2a. Contract pass (features with a locked `## Contract`).** For every row of the Endpoints
table: the route exists with that method and path, requires that auth / role, and returns the
listed success status and each listed error (drive it through the project's HTTP test client
or the running app). Compare the real response fields with the Examples — a missing, renamed
or extra field, a different status or error code, or an endpoint not in the contract is a bug
(`important`; `critical` when a client following the contract would break). If the stack
generates OpenAPI, diff the generated document against the table too. Tables and columns are
checked against `### Data` / `database.md`.
For the other contract kinds (`/contract` → Other contract kinds) check the same way against
what was locked — **MCP server:** every tool, resource and prompt exists with exactly the
locked name, description text and input schema, is read-only or write as locked, takes the
tenant from the token, and a tenant-isolation test exists for it; **smart contract:** every
function, event, custom error and role matches the locked signatures (compare with the
compiler's ABI output), the storage layout matches `context/storage.md`, and every locked
invariant has an invariant test that ran.

**2b. Browser pass (UI features with a locked `## Screens & flows`).** Code that looks right can
still behave wrong, so walk it once: start the app with the dev command from `architecture.md`
(in the background, if it is not already running; stop it when done), and with Playwright open
each screen in the Screens table and perform each numbered flow as its role (mock or seed the
API as the project's e2e setup does). Check: the screen exists at its route, each click does
what the flow says, each modal opens and its actions work, the listed states render. Take one
screenshot per screen (1× scale) and compare it with its artboard for structure and
hierarchy — not pixel equality. Every mismatch is a bug with the flow number
(`important`; `critical` when a flow cannot be completed). If the app cannot start or there
is no Playwright, say so in the report as "Browser pass: not run — <reason>" — never claim it.
Skip with `/review NN --no-browser`. Run it once per review, not per capability.
On a stack with no browser (native mobile, desktop widgets) the same pass runs through that
stack's own UI runner — the end-to-end / UI-test command in `architecture.md` → Commands
(simulator, emulator or offscreen window), with its screenshot facility. If this machine
cannot run it (no simulator, no display, wrong OS), report "UI pass: not run — <reason>" and
list the flows the developer must walk by hand — never claim it.

**Design judgement (same pass, same screenshots — UI features).** Judge each screen against
`context/design.md` (§1 direction, §2 banned patterns, the screen recipes) using the audit
order in `.claude/skills/prototype/references/craft.md` when that file exists. Never judge
against your own taste: §1 still TBD → report "design not judged — no direction set". At most
10 findings, most visible first, skipping what the design lint reported. Each is a bug:
**safe fix** (restores what the docs already decide — token, scale step, missing state, icon
for emoji) → `minor`, `open`, with the exact change; **decision** (changes the look or
content) → `needs-decision` with two options and a recommendation. No screenshots (browser
pass not run, mobile app) → judge from the code and say so.

**3. Standards.** `AGENTS.md` §5 gates 6–7: placement and test structure per
`architecture.md`; file naming; input validation; the response envelope; auth on
protected routes and ownership checks; error codes from the shared constants; schema per
`database.md` (API); tokens only, `design.md` §1 Design direction, §2 Banned patterns and the screen recipes,
loading/empty/error states, a11y basics (UI). Duplicated operational mechanics (`AGENTS.md` §5 gate 6) are an
`important` bug. So is over-built code (`project-standards.md` → Write the smallest complete
change): options, wrappers or abstractions nothing uses, a new dependency for a few lines, code
for a need the feature does not have — `minor` unless it hides a real defect. List `shortcut:`
comments the feature added (`kit_check.py --debt`) in the report.

## 5. Write bugs

Re-read `context/bugs.md` right before writing. For each new finding, add a block at the
top of the bug blocks (format: `AGENTS.md` §3), `Status: open`, `Found: <today> by /review`.

- ID `BUG-NN-<n>`: next number after the highest existing `BUG-NN-*`; never reuse.
- Already filed and still present: don't duplicate it; mention it in the report.
- Filed as `solved` but back again: set it to `open` and add a `Reopened: <date>` line.
- Severity: `critical` = gate fails, data loss, security or personal-data leak, wrong
  money; `important` = a capability misbehaves; `minor` = standards or style.
- A missing (not built) capability is **not** a bug.
- Recount the summary table from the blocks.

## 6. Write the feature file

Re-read the feature file right before writing. Change only:
- the checkbox of each capability line (the wording stays byte-for-byte);
- the `Status:` header line: none ticked → `todo`; some, or all with open bugs →
  `in-progress`; all ticked and no open bug → `done`;
- the `## Check log` section, newest entry first:

```markdown
### YYYY-MM-DD — /review: 4/10 available, 2 bugs
- [x] Sign-in — `src/modules/auth-module/routes/auth.routes.ts`, test `test/modules/auth-module/routes/auth.routes.spec.ts` passes
- [ ] Sessions list — not built (route not registered)
- [ ] Refresh rotation — broken: BUG-01-3 (old refresh token still accepted)
- Gates: lint ✓ typecheck ✓ build ✓ test ✗ (1 failing)
- Warnings: depends on FEAT-00 (in-progress)
```

Keep only the 5 newest entries.

## 7. Update the tracker and stop

In `context/progress-tracker.md` (re-read before writing): the FEAT-NN row with status,
`[x]/total`, open bugs and today's date; one Session notes line; and `## Next`:
`Run /solve NN` when bugs are open, otherwise `Build the [ ] capabilities of FEAT-NN`, or
`FEAT-NN is done` when everything is `[x]` with no open bug.

Run `python3 .claude/skills/feature-build/scripts/kit_check.py --feature NN` and fix any error this review caused. Then run `python3 .claude/skills/feature-build/scripts/forge_sync.py` — it publishes features and bugs as Forgejo / Gitea issues and skips itself when not configured.

Report: the gates line, the contract pass result (endpoints checked / mismatches), the browser pass result (flows walked / failed / not run), `x/total available`, the kit-check result, the not-built list, the bug list with
severities, warnings, a "Skipped / not checked" line, and the **verdict**: `Converged` (every
capability `[x]`, no open bug, all gates and passes green) or `Not converged — <n> open, next:
/solve NN`. Then stop. Do not build, do not fix.
