# Project Overview

A concise, high-level summary of this project. Every agent reads this before any
feature work. This is the **proposed, planned foundation** for a currently empty
project — the canonical FastAPI sibling to the `typescript-express-monolith-api` reference
template. No code exists yet; this file defines what gets built first.

## What we are building

A production-ready **FastAPI + Python modular-monolith backend API**. A single
deployable that hosts independent domain modules (identity, messaging, notification,
payment, audit, analytics) behind one ASGI HTTP surface, backed by PostgreSQL
(async SQLAlchemy 2.0 + asyncpg) with Redis, Kafka, and RabbitMQ for cache,
events, and background work.

## Goals

1. Ship a hardened backend foundation: auth, RBAC, async events, payments,
   observability, and graceful lifecycle — production-grade from the first commit.
2. Keep domain modules isolated so they can be developed, tested, and reasoned about
   independently while deploying as one unit.

## Platforms

| Surface | Tech | Who uses it |
| --- | --- | --- |
| HTTP API | FastAPI (`/api/v1`) on uvicorn/gunicorn | web/mobile clients, integrations |
| Realtime | FastAPI WebSockets (JWT handshake) | authenticated clients |
| API docs | OpenAPI auto-generated (`/docs`, `/redoc`) | developers |
| Webhooks | Stripe, Telegram | external services |

## Core flows

1. A client authenticates (email/phone + password, OAuth, or 2FA) and receives a
   JWT access + refresh token pair.
2. Authenticated requests hit `/api/v1/*`; dependencies (`Depends`) enforce auth,
   roles/permissions, and rate limits before the route handler runs.
3. State changes write a domain event to the outbox in the same DB transaction; the
   sweeper publishes it to Kafka; module subscribers react (welcome email, analytics,
   notifications).
4. Background workers (Celery / aio-pika consumers, scheduled tasks) handle email
   delivery, payments reconciliation, and recurring work.

## Roles

| Role | Description |
| --- | --- |
| user | standard authenticated account |
| admin | elevated access to admin endpoints |
| _(RBAC)_ | roles + permissions tables drive a permission dependency; extend per project |

## Key constraints

- Money/payments via Stripe; webhook bodies must stay raw bytes for signature verification.
- All secrets ≥ 32 chars; env validated at boot via Pydantic Settings or the process refuses to start.
- Soft deletes + a 30-day GDPR deletion window on user accounts.
- All user-facing strings localized through i18n.

## In scope (this milestone)

- Feature areas become `context/features/` specs. The first is **01-setup-backend**
  (project + Docker + infra connections + env scaffold). Domain modules follow.

## Out of scope

- Frontend/UI (this is a backend-only project — `context/ui-rules.md` / `context/ui-context.md` are inert here).
- Infrastructure provisioning beyond the provided Docker Compose stacks.
