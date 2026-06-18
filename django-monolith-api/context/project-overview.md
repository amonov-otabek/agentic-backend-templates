# Project Overview

A concise, high-level summary of this project. Every agent reads this before any
feature work. This describes the **planned foundation for a currently empty project** —
`backends/django-python` has no code yet. The stack and conventions below are the
locked, canonical starting point; treat them as the target, not as existing code.

## What we are building

A production-ready **Django 5 + Django REST Framework modular-monolith backend API**.
A single deployable Django project that hosts independent domain apps (identity,
messaging, notification, payment, audit, analytics) behind one HTTP surface, backed by
PostgreSQL (Django ORM) with Redis, Kafka, and Celery for cache, events, and background
work. It mirrors the feature ambition of the sibling Express/Fastify/Nest templates,
expressed in Django idioms.

## Goals

1. Ship a hardened backend foundation: auth, RBAC, async events, payments,
   observability, and graceful lifecycle — production-grade from the first commit.
2. Keep domain apps isolated (one Django app per domain) so they can be developed,
   tested, and reasoned about independently while deploying as one unit.

## Platforms

| Surface | Tech | Who uses it |
| --- | --- | --- |
| HTTP API | Django REST Framework (`/api/v1`) | web/mobile clients, integrations |
| Async tasks | Celery workers (Redis broker) | background delivery, reconciliation |
| API docs | drf-spectacular + Swagger UI (`/api/docs`) | developers |
| Webhooks | Stripe, Telegram | external services |

## Core flows

1. A client authenticates (email/phone + password, OAuth, or 2FA) and receives a
   JWT access + refresh token pair via `djangorestframework-simplejwt`.
2. Authenticated requests hit `/api/v1/*`; DRF authentication + permission classes
   enforce auth, roles/permissions, and throttling before the view runs.
3. State changes write a domain event to the outbox table in the same DB transaction;
   a Celery beat sweeper publishes it to Kafka; app subscribers react (welcome email,
   analytics, notifications).
4. Background jobs (Celery tasks, Celery beat schedules) handle email delivery,
   payments reconciliation, and scheduled work.

## Roles

| Role | Description |
| --- | --- |
| user | standard authenticated account |
| admin | elevated access to admin endpoints |
| _(RBAC)_ | roles + permissions models drive a DRF permission class; extend per project |

## Key constraints

- Money/payments via Stripe; webhook bodies must stay raw bytes for signature verification.
- All secrets ≥ 32 chars; settings validated at startup or the process refuses to boot.
- Soft deletes + a 30-day GDPR deletion window on user accounts.
- All user-facing strings localized through Django i18n / `gettext`.

## In scope (this milestone)

- Feature areas become `context/features-list/` specs. The first is **01-setup-backend**
  (Django project + Docker + infra connections + settings scaffold). Domain apps follow.

## Out of scope

- Frontend/UI (this is a backend-only project — `context/ui-rules.md` / `context/ui-context.md` are inert here).
- Infrastructure provisioning beyond the provided Docker Compose stacks.
