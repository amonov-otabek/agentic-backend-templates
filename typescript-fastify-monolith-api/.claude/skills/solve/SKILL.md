---
name: solve
description: Fix bugs. Use when the developer runs /solve BUG-NN-x | NN | all, asks to fix a bug found by /review, or describes a bug themselves (/solve "refund button does nothing on mobile") — a described bug is first assessed and recorded in context/bugs.md, then fixed. Diagnoses each open bug, asks the developer whenever the fix needs a decision, fixes it with a regression test, runs the gates, marks the bug solved and re-ticks the feature capability.
argument-hint: BUG-NN-x | NN | all | "<what is wrong>"
---

# /solve <BUG-NN-x | NN | all>

Fixes bugs from `context/bugs.md`, one at a time, and keeps every status in step.
**Decisions belong to the developer** (`AGENTS.md` §6): this skill never picks between real
options on its own.

## 1. Resolve the target

- `BUG-NN-x`: that bug. `NN`: every `open` bug of FEAT-NN. `all`: every `open` bug in the
  app, `critical` first, then `important`, then `minor`.
- **A bug described in words** (no ID): assess it first. Find the feature and capability it
  belongs to, reproduce it, and write a bug block in `context/bugs.md` (next free `BUG-NN-x`,
  `Found: <date> by developer`, Where / Expected / Actual, severity). If it is not a defect
  but a change to what was decided (a different flow, field or rule), say so and point to the
  path (`/prototype NN` or `/contract NN`) instead of fixing. Belongs to no feature → ask.
- Skip bugs that are `solved`, `wont-fix` or `needs-decision` (unless the developer has just
  answered that decision). Nothing open: say so and stop.

## 2. For each bug, in order

**a. Reproduce.** Read the bug block, the feature file and the code at `Where`. Reproduce it
with a failing test (preferred) or a command. If it doesn't reproduce, ask the developer
whether to mark it `wont-fix` or keep it open, and move on.

**b. Diagnose.** Find the root cause, not the symptom: an isolated bug, a wrong foundation
(duplicated mechanics → extract one shared service, `AGENTS.md` §5 gate 6), or a spec that is wrong or
unclear?

**c. Decide: alone or with the developer.** Ask the developer first (options, trade-offs,
your recommendation) when the fix would:
- change behaviour the spec describes, or the spec is the cause;
- change the API contract, the database schema (`context/database.md`), an error code or a job;
- touch security, auth, permissions, personal data or money;
- have more than one reasonable fix, or need more than the files near `Where`.

While waiting, set `Status: needs-decision` and continue with the next bug. When the
developer answers, write `Decision: <question> → <answer> (<date>)` on the bug, set it back
to `open`, and fix it. A plain one-way fix inside the feature's own code needs no question.

**d. Fix.** Before editing, find every caller of the code you will touch; fix the cause once, in
the shared code, not in each caller. Smallest change that removes the root cause. Keep the failing test from step a
as the regression test, at its mirrored path in `test/`.

**e. Verify.** Run the gates (`AGENTS.md` §5) on changed files and related tests. For a
design bug from `/review`, re-run the design lint on the changed files and re-check that one screen. Failing
after one corrective attempt: stop, report the diagnosis, leave the bug `open`. No third
identical attempt.

**f. Update statuses right away, bug by bug** (re-read each file before writing):
- `context/bugs.md`: `Status: solved`, a `Fix:` line (what changed, which test proves it,
  date); recount the summary table.
- Feature file: re-tick `[x]` the capability the bug unticked, if it has no other open bug;
  add a Check log entry `### <date> — /solve: BUG-NN-x solved`; recompute `Status`.
- `context/progress-tracker.md`: the FEAT-NN row and one Session notes line.
- `context/memory/patterns.md` or `decisions.md`: only if the fix taught something new.

## 3. Finish

Set `## Next` in `context/progress-tracker.md`: `Run /review NN to confirm` after fixes, or
`Answer the decision on BUG-NN-x` if any is `needs-decision`.

Run `python3 .claude/skills/feature-build/scripts/kit_check.py` and fix any error this run caused. Then run `python3 .claude/skills/feature-build/scripts/forge_sync.py` — it publishes features and bugs as Forgejo / Gitea issues and skips itself when not configured.

Report per bug (and end with a "Skipped / not checked" line): solved / needs-decision (with the question) / not reproduced / stuck (with
the diagnosis). Then stop.
