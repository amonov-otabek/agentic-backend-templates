# UI Context — Design System

**Inert for this project.** `typescript-nestjs-monolith-api` is a **backend-only** NestJS service:
it exposes an HTTP/JSON API, WebSocket, and webhooks — it renders no UI.

There is no design system, no tokens, no theme, and no component registry to fill.
This file and `context/ui-rules.md` exist only to satisfy the shared context layout;
they carry no rules here and require no edits.

- No build should produce UI components, styles, or visual values from this repo.
- UI work belongs to the separate frontend projects, which own their own
  `context/ui-context.md` and `context/ui-rules.md`.
- The live backend contract is `context/api-context.md` (envelope, auth, pagination,
  validation, events) plus `context/architecture.md`.

If a feature appears to need UI, it has been mis-scoped — stop and confirm with the
developer.
