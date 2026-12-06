# Progress Tracker

Single source of truth for build state. Every stage that changes state updates this file
before finishing. Sessions resume from this file, not from chat history.

---

## Next

> The single next action. Every stage updates this line as its last step.

- Run `/review 01` to record what already works, then build or `/solve` from its report.

---

## Features

Statuses: `todo` · `in-progress` · `done` (derived from the capability checkboxes and open bugs).

| Feature | Title | Status | Capabilities ([x]/total) | Open bugs | Updated |
| ------- | ----- | ------ | ------------------------ | --------- | ------- |
| FEAT-01 | Microservices Setup & Scaffold | todo | 0/12 | 0 | 2026-12-05 |
| FEAT-02 | API Gateway (Public Surface + Central Auth) | todo | 0/10 | 0 | 2026-12-05 |
| FEAT-03 | Identity Service | todo | 0/21 | 0 | 2026-12-05 |
| FEAT-04 | Analytic Service | todo | 0/12 | 0 | 2026-12-05 |
| FEAT-05 | Audit Service | todo | 0/11 | 0 | 2026-12-05 |
| FEAT-06 | Payment Service | todo | 0/12 | 0 | 2026-12-05 |
| FEAT-07 | Notification Service | todo | 0/11 | 0 | 2026-12-05 |
| FEAT-08 | Message Service | todo | 0/9 | 0 | 2026-12-05 |
| FEAT-09 | Microservices Testing | todo | 0/9 | 0 | 2026-12-05 |

---

## Session notes

Append-only, newest first. One dated line per significant event (build, review, solve,
scope change), with the gates that ran.

- 2026-12-05: kit migrated to the build → /review → /solve workflow (`features/`, `bugs.md`).
  Capability counts are as written in the specs, not yet verified by `/review`.
- 2026-12-06: template ships docs only — every capability reset to `[ ]`; "Template state"
  notes renamed to "Reference implementation (not shipped)".

---

## Open questions

Questions waiting for the developer, with the options and the recommendation.
