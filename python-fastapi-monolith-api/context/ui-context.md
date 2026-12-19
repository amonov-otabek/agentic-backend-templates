# UI Context — Design System

**This is a backend-only project. There is no UI, and this file is inert.**

This FastAPI service exposes an HTTP/JSON API only — no rendered views, no
components, no design tokens. The donor template's design-system rules
(`context/ui-rules.md`) and this file do not apply and must not drive any work.

- No theme, tokens, typography, spacing, or component registry exist here.
- Agents never create UI components; the gates never audit visual values.
- If a feature appears to require UI, it is out of scope — flag it for the developer.

The only human-facing surface is the auto-generated OpenAPI docs (`/docs`, `/redoc`),
which FastAPI produces from the route `response_model`s — nothing to design here.

See `context/ui-rules.md` (also inert) for the donor's full design-system contract.
