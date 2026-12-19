# Project Overview

A concise, high-level summary of this project. Every agent reads this before any
feature work. Derived from the `typescript-express-monolith-api` reference, re-shaped as a
**microservices** system.

## What we are building

A production-ready **Express + TypeScript microservices backend**: the same six
domains as the monolith reference, but split into **six standalone services behind one
API gateway**. Each service is its own Express 5 app with its **own Postgres database**.
Services coordinate through **Kafka domain events** (events-first), backed by Redis for
cache and RabbitMQ for background work. A shared workspace package
(`packages/shared-contracts`) carries the response envelope, error codes, event schemas,
and cross-service DTOs.

The services:

| Service | Owns | Notes |
| --- | --- | --- |
| identity-service | `users`, roles, permissions, sessions, devices, 2FA, oauth, security | mints JWT access+refresh; publishes `UserSignedUp`/`UserLoggedIn`/… |
| message-service | outbound email/sms delivery | RabbitMQ-backed; consumes `UserSignedUp` → welcome email |
| notification-service | in-app notifications + preferences | consumes domain events → user-facing notifications |
| payment-service | payments, invoices, Stripe | publishes `PaymentConfirmed`/`PaymentRefunded` |
| audit-service | audit logs, security alerts | consumes events → audit trail |
| analytic-service | analytics events + metrics | consumes events → metrics rollups |
| **API gateway** | routing, central auth, rate-limit, docs aggregation | the only public surface |

## Goals

1. Ship a hardened, independently-deployable service fleet: auth, RBAC, async events,
   payments, observability, and graceful lifecycle — production-grade from the first commit.
2. Keep domains isolated by **process and database boundary**, not just folders, so each
   service is developed, tested, deployed, and scaled independently.
3. Make cross-service coordination explicit and durable via events + an outbox, so no
   reaction is lost on a transient outage.

## Platforms / surfaces

| Surface | Tech | Who uses it |
| --- | --- | --- |
| Public HTTP API | API gateway, Express 5 (`/api/v1/*`) | web/mobile clients, integrations — **the only public entry** |
| Per-service HTTP | Express 5 (internal, behind the gateway) | gateway proxy targets; not public |
| API docs | per-service Swagger (`/docs`) + gateway-aggregated (`/api/docs`) | developers |
| Event bus | Kafka topics (`user.events`, `payment.events`, …) | inter-service reactions |
| Webhooks | Stripe (payment-service), Telegram (message-service) | external services |

## Core flows

1. **Auth via identity → gateway.** A client authenticates against identity (through the
   gateway) and receives a JWT access + refresh pair. On every subsequent request the
   gateway verifies the token once, injects `x-user-id` / `x-roles`, and proxies to the
   owning service, which trusts those headers and re-checks critical permissions.
2. **Event-driven cross-service reactions.** A state change writes a domain event to the
   owning service's outbox in the same transaction; that service's sweeper publishes it to
   Kafka; other services' subscribers react — e.g. identity `UserSignedUp` → message
   (welcome email) + analytic (signup metric) + notification (welcome notification).
3. **Background jobs.** message/notification services pull RabbitMQ/BullMQ jobs for email
   and sms delivery; payment-service reconciles via Stripe webhooks.
4. **Tracing.** The gateway stamps a trace-id on ingress; it flows service → event so a
   single user action is traceable across the fleet.

## Roles

| Role | Description |
| --- | --- |
| user | standard authenticated account |
| admin | elevated access to admin endpoints |
| _(RBAC)_ | identity owns the roles + permissions tables; the gateway forwards roles as `x-roles`; each service enforces permissions it cares about |

## Key constraints

- **DB-per-service**: no shared database, no cross-service FKs or joins. Non-identity
  services store `user_id` references only.
- **Events-first**: cross-domain reactions go over Kafka; synchronous service calls are the
  exception (circuit breaker + timeout, developer sign-off).
- **Gateway-only public surface**: services are never exposed directly.
- Money/payments via Stripe; webhook bodies stay raw for signature verification.
- All secrets ≥ 32 chars; env validated at boot or the process refuses to start.
- Soft deletes + a 30-day GDPR deletion window on identity accounts (other services react
  to `AccountDeleted` to purge their own references).
- All user-facing strings localized through i18n (keys in shared-contracts).

## In scope (this milestone)

- Feature areas become `context/features/` specs. The first is **01-setup-backend**
  (pnpm workspace + gateway + shared-contracts + per-service skeletons + Docker + infra
  connections + env scaffold). Domain services follow, each built like a monolith module
  but as its own deployable.

## Out of scope

- Frontend/UI (this is a backend-only project — `context/ui-rules.md` / `context/ui-context.md` are inert here).
- Infrastructure provisioning beyond the provided Docker Compose stacks (no Kubernetes/mesh in the template).
- A service registry / discovery system beyond the gateway's static prefix→URL map.
