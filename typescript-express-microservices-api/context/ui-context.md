# UI Context — Design System

**Inert for this project.** `typescript-express-microservices-api` is a **backend-only** service: it
exposes an HTTP/JSON API, Socket.IO push, and Swagger docs — there is no frontend,
no rendered views, and no design system.

- There are no tokens, themes, typography, spacing, or component registry to maintain.
- `context/ui-rules.md` is likewise inert here — do not apply it to backend work.
- Any visual contract for clients consuming this API lives in those clients' own repos.

If a future feature introduces a UI surface, populate this file from the standard design-system
template before building it (lock the design system first — retrofitting one is how
features get rebuilt). Until then, route all work through `context/api-context.md`,
`context/api-rules.md`, `context/architecture.md`, and `context/project-standards.md`.
