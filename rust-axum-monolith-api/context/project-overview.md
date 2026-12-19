# Project Overview

A concise, high-level summary of this project. Every agent reads this before any
feature work. Planned foundation of the `rust-axum-monolith-api` template.

## What we are building

A production-ready **Rust (Axum + SQLx) modular-monolith backend API**. A single
deployable that hosts independent domain modules (identity, messaging, notification,
payment, audit, analytics) behind one HTTP surface, backed by PostgreSQL with Redis,
Kafka, and RabbitMQ for cache, events, and background work.

## Goals

1. Ship a hardened backend foundation: auth, RBAC, async events, payments, realtime,
   observability, and graceful lifecycle — production-grade from the first commit.
2. Keep domain modules isolated so they can be developed, tested, and reasoned about
   independently while deploying as one unit.

## Platforms

| Surface | Tech | Who uses it |
| --- | --- | --- |
| HTTP API | Axum 0.8 (`/api/v1`) | web/mobile clients, integrations |
| Realtime | WebSocket (JWT-authed upgrade) | authenticated clients |
| API docs | utoipa + Swagger UI (`/api/docs`) | developers |
| Webhooks | Stripe, Telegram | external services |

## Core flows

1. A client authenticates (email/phone + password, OAuth, or 2FA) and receives a
   JWT access + refresh token pair.
2. Authenticated requests hit `/api/v1/*`; extractors and layers enforce auth,
   roles/permissions and rate limits before the handler runs.
3. State changes write a domain event to the outbox in the same transaction; the
   sweeper publishes it to Kafka; module subscribers react (welcome email, analytics,
   notifications).
4. Background jobs (queues, cron) handle email delivery, payments reconciliation,
   and scheduled work.

## Roles

| Role | Description |
| --- | --- |
| user | standard authenticated account |
| admin | elevated access to admin endpoints |
| _(RBAC)_ | roles + permissions tables drive a permission middleware; extend per project |

## Key constraints

- Money/payments via Stripe; webhook bodies must stay raw for signature verification.
- All secrets ≥ 32 chars; env validated at boot or the process refuses to start.
- Soft deletes + a 30-day GDPR deletion window on user accounts.
- All user-facing strings localized through i18n.

## In scope (this milestone)

- Feature areas become `context/features/` specs. The first is **01-setup-backend**
  (project + Docker + infra connections + env scaffold). Domain modules follow.

## Out of scope

- Frontend/UI (this is a backend-only project — `context/ui-rules.md` / `context/ui-context.md` are inert here).
- Infrastructure provisioning beyond the provided Docker Compose stacks.
