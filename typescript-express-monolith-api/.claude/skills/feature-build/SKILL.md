---
name: build
description: Build a feature from its capability checklist (UI features must have a locked prototype first — see the prototype skill). Use when the developer says "build FEAT-NN", "build feature NN", "/build NN" or asks to build one capability of a feature. Builds the unticked capabilities one by one (code → test at the mirrored path → gates → tick with evidence), runs the design lint for UI changes, runs kit_check, updates the tracker, reports and stops. Never starts /review or /solve by itself.
argument-hint: "FEAT-NN [capability text]"
allowed-tools: Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/kit_check.py" *), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/forge_sync.py" *), Bash(python3 .claude/skills/feature-build/scripts/design_lint.py *)
---

# Build

You build what a feature file says is missing, and nothing else. `AGENTS.md` is the law;
this skill is the order of work so no step is skipped. Arguments: `$ARGUMENTS`.

## 0a. Pick the lane (say it in your first line, with the reason)

`AGENTS.md` §2 → Lanes. **Small** (one small change: no new screen, endpoint, table or
dependency, no open decision): do it now — change, test if it is logic, gates on the changed
files, `kit_check`, one Session notes line; skip the rest of this skill except §4's report.
**Medium** (one capability of a feature that is already locked): steps 1–4 for that
capability. **Large** (a whole feature, or anything touching schema, money or security): the
full skill, and before any code show the plan — files to create or change, the order, risks,
what you will not do — and wait for the developer's "go". If the work outgrows its lane (a
small fix needs a new field or screen), stop and say so.

## 0. Preflight — stop and ask if any fails (Medium and Large)

1. `context/features/NN-*.md` exists and has a Goal and Capabilities. One capability named
   → build only that one.
2. `context/project-overview.md` and `context/architecture.md` hold no `TBD` that this work
   depends on. UI work: `context/design.md` §1 Design direction is filled.
3. Every `Depends on: FEAT-MM` is `done` in `context/progress-tracker.md` — if not, warn and
   ask whether to continue.
4. UI feature (the template has `context/design.md` and the feature has screens): its header
   must say `- Prototype: locked …` and it must have a filled `## Screens & flows` section.
   `pending` or `in review` → stop: tell the developer the path is `/prototype NN` → review on
   the canvas → `/prototype NN lock` → build. Build anyway only if they say so explicitly;
   record that in the Session notes.
5. Backend feature (its header has a `- Contract:` line): it must say `locked …` (or `not needed`)
   and `## Contract` must start with `Locked`. `pending` or `in review` → stop: the path is
   `/contract NN` → the developer reviews → `/contract NN lock` → build. Build anyway only if
   they say so explicitly; record that in the Session notes.
6. Baseline: `python3 "${CLAUDE_SKILL_DIR}/scripts/kit_check.py" --feature NN`. Errors that
   were there before you started are drift: report them and ask; never fix silently.

## 1. Read (once, not per capability)

The feature file (all of it), `architecture.md` (folder + test structure, commands),
`project-standards.md`, `memory/patterns.md` + `memory/decisions.md`, and for the kind of
work: `ui-rules.md` + `ui-context.md` + `design.md`, or `api-rules.md` + `api-context.md` +
`database.md` (or `storage.md` + `security-rules.md` in a smart-contract template); plus `ai-rules.md` when it exists. Third-party APIs: check the installed version's types/source before use.

## 2. For each unticked capability, in order

1. **Plan** — files to touch per `architecture.md`; anything the docs don't settle that
   changes behaviour, contract, schema, security or money → ask (options + recommendation),
   then continue with the next capability while you wait.
2. **Code** — the smallest complete change (`project-standards.md` → Write the smallest
   complete change: reuse before writing, no code nobody asked for, never cut validation,
   error handling, security or accessibility; a known limit gets a `shortcut:` comment); screens, modals, states and clicks
   exactly as `## Screens & flows` and its artboards say — anything they do not cover is a
   question for the developer, never an invention; endpoints, fields, status codes, error codes and tables exactly as the
   locked `## Contract` says, with the same rule for anything it does not cover; reuse existing services
   instead of duplicating calls or transformations.
3. **Test** — happy path + at least one edge case, at the mirrored path in `test/`.
4. **Every gate in `AGENTS.md` §5 that applies**, on changed files and related tests, one
   heavy check at a time. Gate numbers differ per template, so go by name: UI files changed →
   the design-lint gate (`python3 .claude/skills/feature-build/scripts/design_lint.py`); a
   prompt, model, retrieval, agent or tool changed (`context/ai-rules.md` exists) → the evals
   gate: run the smoke suite, compare with the baseline, ask before the full suite.
5. **Tick** `[x]` only when every gate is green. Failing after one corrective attempt →
   leave `[ ]`, write the diagnosis in the report, move on. No third identical attempt.
6. Update the registries you touched (endpoints in `api-context.md`, components in
   `ui-context.md`).

## 3. Close

1. Feature `Status` (derived: todo / in-progress / done), `progress-tracker.md` row, one
   Session notes line, and the `## Next` line (usually `/review NN`).
2. `memory/patterns.md` / `decisions.md` — only genuinely new knowledge, deduplicated.
3. `python3 "${CLAUDE_SKILL_DIR}/scripts/kit_check.py" --feature NN` → zero errors. Fix
   what your build caused; report anything older.
4. `python3 "${CLAUDE_SKILL_DIR}/scripts/forge_sync.py"` — publishes features and bugs as Forgejo /
   Gitea issues; it skips itself when not configured. A sync failure is reported, never hidden.

## 4. Report and stop

```
BUILD — FEAT-NN <title>
Built:     [x] <capability> — <file> · <test that proves it>
Not built: [ ] <capability> — <failed gate / question>
Gates:     lint ✓ · typecheck ✓ · build ✓ · tests ✓ · design lint ✓ (UI) · evals ✓ <scores vs baseline> (AI)
kit-check: 0 errors
Questions: <decisions waiting for the developer>
Skipped / not checked: <what you left out or could not verify, and any risk — or "nothing">
Next: /review NN
```

Do not start `/review` or `/solve`. The developer starts the next stage.
