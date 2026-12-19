# Project Overview

A concise, high-level summary of this project. Every agent reads this before any
feature work. Derived from the `typescript-nestjs-monolith-api` reference template.

## What we are building

A production-ready **NestJS + TypeScript modular-monolith backend API**. A single
deployable that hosts independent domain modules (identity, message, audit, analytic,
notification, payment) behind one HTTP surface, backed by PostgreSQL with Redis,
Kafka, and RabbitMQ for cache, events, and background work. Same domain logic as the
Express reference, expressed through NestJS mechanisms (modules, controllers,
providers, guards, filters, interceptors, pipes).

## Goals

1. Ship a hardened backend foundation: auth, RBAC, async events, payments, realtime,
   observability, and graceful lifecycle — production-grade from the first commit.
2. Keep domain modules isolated so they can be developed, tested, and reasoned about
   independently while deploying as one NestJS application.

## Platforms

| Surface | Tech | Who uses it |
| --- | --- | --- |
| HTTP API | NestJS on Fastify adapter (`/api/v1`) | web/mobile clients, integrations |
| Realtime | WebSocket (`ws` library + manual socket registry in `shared/providers/realtime.provider.ts`, JWT handshake) | authenticated clients |
| API docs | Swagger UI via `@nestjs/swagger` (`/api/docs`) | developers |
| Webhooks | Stripe, Telegram | external services |

## Core flows

1. A client authenticates (email/phone + password, OAuth, or 2FA) and receives a
   JWT access + refresh token pair.
2. Authenticated requests hit `/api/v1/*`; the global `JwtAuthGuard` and
   `PermissionGuard` enforce auth and roles/permissions before the controller runs.
3. State changes publish a domain event directly to Kafka via `producer.send()`
   (best-effort after the DB write — the transactional outbox is scaffolded but NOT
   wired); module subscribers react (welcome email, analytics, notifications).
4. Background jobs (RabbitMQ queues, `@nestjs/schedule` cron) handle email/SMS
   delivery, payments reconciliation, and scheduled rollups.

## Roles

| Role | Description |
| --- | --- |
| user | standard authenticated account |
| admin | elevated access to admin endpoints |
| _(RBAC)_ | roles + permissions tables drive `@RequirePermissions()` + `PermissionGuard`; extend per project |

## Key constraints

- Money/payments via Stripe; webhook bodies must stay raw for signature verification
  (a Fastify content-type parser keeps `rawBody` on the request).
- All secrets ≥ 32 chars; env validated at boot (Zod) or the process refuses to start.
- Soft deletes + a 30-day GDPR deletion window on user accounts.
- All user-facing strings localized through i18n.

## In scope (this milestone)

- Feature areas become `context/features/` specs. The first is **01-setup-backend**
  (project + Docker + infra connections + env scaffold). Domain modules follow.

## Out of scope

- Frontend/UI (this is a backend-only project — `context/ui-rules.md` / `context/ui-context.md` are inert here).
- Infrastructure provisioning beyond the provided Docker Compose stacks.
