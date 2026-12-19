---
name: setup
description: Set up a new project from a template — interview the developer and fill context/project-overview.md, confirm context/architecture.md, fill context/design.md §1 Design direction (UI), context/database.md conventions (backend) and context/ai-rules.md decisions (AI), and turn the in-scope list into feature files. Use only when the developer runs /setup or asks to set up / initialise the project. Never writes application code.
argument-hint: "[overview | architecture | design | database | features]"
disable-model-invocation: true
allowed-tools: Bash(python3 .claude/skills/feature-build/scripts/kit_check.py *)
---

# Setup

You turn a copied template into this developer's project by asking, not guessing. You
only edit files under `context/`. Arguments: `$ARGUMENTS` — run one part only, or all
parts in order when empty.

## Rules

- Ask the way `AGENTS.md` §6 → How to ask says: one question at a time, concrete options, a
  recommended one first, a short reply accepted. Setup may ask more than five in total, in
  rounds — say how many remain.
- Show what you will write before writing a file that already has real content. Never
  delete content the developer wrote; template demo content may be replaced once confirmed.
- Unknown answers stay `TBD` — never invent a business rule, price, limit or brand.

## 0. Detect

If the project already has application code (source folders, a manifest with dependencies, an
old `specs/` folder), stop and say: `/setup` is for a project starting from a template — for
existing code the path is `/adopt`. Continue only if the developer confirms a fresh start.

Read `CLAUDE.md`, `context/project-overview.md`, `context/architecture.md`,
`context/features/`, and `context/design.md`, `context/database.md` and `context/ai-rules.md` where they exist. Tell the developer
in 3 lines: the stack, whether the overview is a placeholder or the template's demo
product, and how many feature files exist. Ask: **keep the demo product and adapt it, or
replace it with yours?**

## 1. Overview → `context/project-overview.md`

Ask: what it is and for whom (2–3 sentences); the 2 goals; surfaces/platforms; the core
user flow (3–6 steps); roles; key business rules (money, limits, time zones, compliance);
in scope for this milestone; out of scope. Write each section; keep it short.

## 2. Architecture → `context/architecture.md`

Templates ship the stack already filled. Confirm only: app/package name, API base URL and
environments, the commands (dev, lint, typecheck, build, tests) still match, and anything
the developer adds (auth provider, payments, storage). Change only what they confirm.

## 3a. Design direction (UI templates) → `context/design.md` §1

Prefer showing over asking: if the `prototype` skill is present, run `/prototype design` — it
draws three directions and the Components page on the project's canvas, and writes §1 from the
developer's choice. Without it: ask for the product feel (3 adjectives) and 1–3 reference products. Then propose **three
directions** that fit those answers, each as one line per §1 field (fonts, colour + accent
rule, density, radius, shadow, icons, motion, imagery, gradients). Avoid everything in §2
Banned patterns. The developer picks or mixes; write the chosen lines into §1 so no `TBD`
is left. Remind them to set the matching tokens in `ui-context.md`.

## 3b. Database conventions (backend templates) → `context/database.md`

Confirm: database engine, naming (snake_case tables, plural or singular), id type (UUID /
bigint), timestamps and soft delete, money type and currency, tenancy. Write the answers.

## 3c. AI rules (templates with `context/ai-rules.md`)

Every `TBD` in that file is a decision — ask, never guess: the main model and whether a
cheaper second model is used for sub-steps; the effort level per route; the eval thresholds
and tolerance (propose starting values and say they are starting values); daily budget per
workspace; data-retention needs (zero data retention or HIPAA rules out some hosted features —
say which). Write the answers; leave `TBD` only where the developer says "decide later".

## 4. Features → `context/features/`

1. Map the in-scope list to features. For each existing template feature, ask: keep,
   adapt, or archive. Archive = move to `context/features/_archive/` (never delete).
2. New features: copy `context/features/_template.md` to `NN-<module>.md` (next free
   number), fill the header, Goal and 4–10 testable Capabilities, all `[ ]`, Status `todo`; set
   `- Prototype:` / `- Contract:` to `pending` (or `not needed (<reason>)`) where the template has them.
   Show the capability lists for confirmation before writing.
3. Rebuild the Features table in `context/progress-tracker.md` (one row per active feature,
   `todo`, `0/<total>`, `0` open bugs, today's date) and set `## Next` to
   `/prototype 01` for a UI project (then lock, then build), otherwise `build FEAT-01`; say that
   backend features with endpoints go `/contract NN` → lock → build (or the first feature with no unmet dependency).

## 5. Check and report

Ask once whether work should be visible as issues in Forgejo / Gitea; if yes, tell the developer
to set `FORGE_URL`, `FORGE_REPO` and `FORGE_TOKEN` in their environment (never in a file that is
committed) and run `python3 .claude/skills/feature-build/scripts/forge_sync.py --check`, then the sync.

Run `python3 .claude/skills/feature-build/scripts/kit_check.py` → zero errors; list remaining
`TBD` warnings as open questions in the tracker. Report: files changed, features kept /
archived / added, open questions, and the next command. Stop.
