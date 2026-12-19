---
name: adopt
description: Bring an existing codebase into this build kit — including a project built with Spec Kit. Use only when the developer runs /adopt or asks to adopt, import or migrate an existing project. Reads the code and any specs (specs/*/spec.md, plan.md, tasks.md, a constitution), writes the kit's context files and one feature file per existing feature with every capability unticked, records the target code structure, and adds a structure-alignment feature for the tidy-up. Never changes application code and never deletes existing specs.
argument-hint: "[detect | architecture | features | all]"
disable-model-invocation: true
allowed-tools: Bash(python3 .claude/skills/feature-build/scripts/kit_check.py *), Bash(python3 .claude/skills/feature-build/scripts/forge_sync.py *)
---

# Adopt an existing project

`/setup` starts a project from a template. `/adopt` is for code that already exists — often
working, often messy. It does not tidy anything: it writes down **what exists**, **what the
developer wants it to look like**, and turns the gap into reviewable work. The tidy-up then
happens through the normal path (`/review` → `/solve`), in small steps with tests green.

Arguments: `$ARGUMENTS` — one part, or all parts in order when empty.

## Rules

- **Read-only on application code.** You write only `CLAUDE.md`, `AGENTS.md` (when missing) and
  files under `context/`. No file is moved, renamed, reformatted or deleted by this skill.
- **Never delete or edit the old specs** (`specs/`, `.specify/`, docs). They stay as the archive;
  each feature file links to its source.
- **Nothing is ticked.** Every imported capability starts `[ ]`, whatever the old task list
  says. `/review` decides what really works.
- Ask as `AGENTS.md` §6 → How to ask says. Unknown stays `TBD`; never invent a business rule.
- Before starting: the working tree is committed and you are on a branch, so the adoption is
  one reviewable change.

## 0. Preconditions

The kit files must be in the project root (`CLAUDE.md`, `AGENTS.md`, `context/`, `.claude/`),
copied from the template closest to this stack (or from `agentic-features` when none fits). If
they are missing, stop and say which template to copy. If `context/` already holds this
project's real content, stop and ask — this skill does not overwrite an adopted project.

## 1. Detect (report before writing anything)

- **Stack and commands:** from the manifest and lock files, scripts and CI config — the real
  dev, lint, typecheck, build and test commands, each run once to see whether it works.
- **Structure as it is:** the folder tree two levels deep, where routes / services / data access
  / UI components / tests actually live, and where the same concern lives in several places.
- **Existing specs:** Spec Kit (`.specify/`, `specs/<nnn-name>/{spec,plan,tasks,research,
  data-model,quickstart}.md`, `contracts/`, `checklists/`, a `constitution.md`), other docs,
  an issue tracker export. List what you found and what you did not.
- **State of health:** do the build and tests pass today? How many tests, where? Hardcoded
  config (URLs, ports, keys, magic numbers), duplicated logic, files over ~400 lines — counts
  and the five worst examples, not a full list.

Show this report and ask: keep the current structure as the standard, or move to the
template's structure (or a mix)? This is the developer's decision and drives everything after.

## 2. Architecture → `context/architecture.md`

Write the **target** as the contract (stack, commands that really work, folder structure, test
structure, boundary rules). Add one section the templates do not have:

```markdown
## Migration map (as is → target)

| Today | Target | Why | Risk |
| --- | --- | --- | --- |
| `src/routes/payments.js` holds SQL | SQL in `src/modules/payment/repository` | boundary rule 2 | medium — no tests yet |
```

Fill `context/project-standards.md` from the template, then merge the old constitution or
coding rules into it: each old rule is kept, dropped or changed — list the three groups and
let the developer confirm. A rule that conflicts with this kit (for example "tests are
optional") is a question, not a silent choice. UI projects: read the existing tokens, fonts
and colours into `context/ui-context.md` and propose `context/design.md` §1 from what is
there; anything unclear stays `TBD` for `/prototype design`.

## 3. Features → `context/features/NN-<name>.md`

One feature file per existing feature, numbered in dependency order (foundation first).

**From Spec Kit** (`specs/<nnn-name>/`):

| Spec Kit file | Goes to |
| --- | --- |
| `spec.md` summary / user stories | `## Goal` |
| functional requirements, acceptance scenarios, success criteria | `## Capabilities` — one testable line each, all `[ ]` |
| `## Clarifications` | `### Decisions` (`question → answer (date)`) |
| `data-model.md`, `contracts/` | `## Contract` (kept as a draft — header `- Contract: in review`) |
| `plan.md`, `research.md`, `quickstart.md` | `## Notes` (what still binds; drop restated boilerplate) |
| `tasks.md` | `## Notes` → "Build breakdown (from the original tasks)", checkboxes removed |

End each file's Notes with `Source: specs/<nnn-name>/ (archived, not maintained)`.

**Without specs:** derive features from the code — routes, modules, screens, jobs — and the
README. Propose the list with one line each and let the developer confirm it before writing.

Header lines: `Status: todo`; UI features `- Prototype: pending`; API features
`- Contract: in review` when a draft was imported, else `pending`. Say in the report that for
existing code `/contract NN` and `/prototype NN` first **document what the code does**, then
the developer changes what they want changed, then locks.

## 4. The tidy-up gets a home → `context/features/NN-structure-alignment.md`

Add one last feature whose capabilities are the migration map, grouped into steps that can each
be done and verified alone, for example:

- `[ ]` Every test lives under `test/` at its mirrored path (`context/.kit-baseline.json` lists no
  legacy test and `kit_check` reports none outside).
- `[ ]` No SQL outside repository files (grep for the query API returns only repository paths).
- `[ ]` No hardcoded URLs, ports, keys or limits outside the config module.
- `[ ]` No source file over 400 lines; `<the five named ones>` are split.
- `[ ]` Duplicated `<named logic>` exists once, in `<shared place>`.

Each line names how it is proven. Note in the file: do these as Medium-lane changes, one
capability at a time, behaviour unchanged, tests green before and after — and add tests first
where a moved area has none.

## 5. Tracker, checks, report

1. `context/progress-tracker.md`: one row per feature (`todo`, `0/<total>`, `0`), a Session
   notes line "adopted from <source> on <date>", `## Next`: `/review 01`.
2. `context/bugs.md` stays empty — `/review` fills it. `context/memory/decisions.md` gets the
   structure decision from step 1.
3. `python3 .claude/skills/feature-build/scripts/kit_check.py --baseline` — records today's
   misplaced test files in `context/.kit-baseline.json` as known legacy, so they warn instead of
   blocking every stage; new misplaced tests still fail. Then `kit_check.py` → zero errors, then
   `kit_check.py --status`, then the forge sync (it skips itself when not configured).
4. Report: what was imported from where; features created; rules kept / dropped / changed;
   what is `TBD`; the health numbers from step 1; and the path from here:
   `/review NN` for each feature (records what really works and every violation as a bug) →
   `/solve` the critical bugs → the structure-alignment feature in small steps.
   Say plainly: from now on use this kit's commands only — running the old spec commands too
   would create two sources of truth. End with "Skipped / not checked".
