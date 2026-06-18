# Feature 02 — API Gateway (Public Surface + Central Auth)

- Feature ID: FEAT-02
- Status: draft   <!-- /parse-features REFUSES to run until you change this to: ready -->
- Depends on: 01 (the monorepo, shared-contracts, the 6 services, and the gateway skeleton must build and boot green first)

> `/parse-features 02` turns the `## Tasks` note below into
> `context/tasks-list/02-api-gateway-tasks.md`. Kit-only: the pipeline builds the
> gateway's routing, central auth, and cross-cutting layer on top of the FEAT-01
> skeleton. No domain-service feature may rely on the public surface until this
> builds and boots green.

## Goal

Turn the gateway skeleton into the single public `/api/v1/*` surface: it
path-prefix-routes to the six domain services, verifies JWTs centrally and injects
trusted identity headers downstream, applies cors/helmet/rate-limit, generates and
propagates request/trace IDs, passes service error envelopes through unchanged, and
exposes an aggregated `/health` plus aggregated Swagger. Clients only ever talk to
the gateway; services are never exposed publicly.

## Scope

- **Single public surface:** the gateway mounts everything under `/api/v1` and is
  the only app reachable by clients. Services stay private (compose network only).
- **Path-prefix routing** (`http-proxy-middleware`, via
  `gateway/src/configs/service-registry.ts`, upstreams resolved by env/DNS from
  FEAT-01):

  | Prefix (`/api/v1/...`) | Upstream service |
  | --- | --- |
  | `/auth`, `/profile`, `/sessions`, `/devices`, `/2fa`, `/oauth`, `/security`, `/admin`, `/password` | identity-service |
  | `/messages` | message-service |
  | `/notifications` | notification-service |
  | `/payments`, `/invoices` | payment-service |
  | `/audit` | audit-service |
  | `/analytics` | analytic-service |

- **Central JWT verification → identity-header injection:** the gateway verifies
  the access JWT once (shared secret / JWKS, shared with identity only), then
  injects trusted `x-user-id` and `x-roles` into the upstream request. It **strips**
  any client-supplied `x-user-id` / `x-roles` so only the gateway can set them.
  Public prefixes (health, login/register, webhooks) bypass auth; protected
  prefixes enforce auth before proxying. Auth failures return a `401`/`403`
  envelope from the gateway; services re-check critical permissions themselves.
- **Request-id / trace-id generation + propagation:** the gateway assigns
  `x-request-id` / `x-trace-id` on ingress (reusing an inbound one if present),
  forwards them to the upstream, and binds them to its `pino` logs for end-to-end
  tracing.
- **Cross-cutting middleware:** cors, helmet, and a Redis-backed rate-limiter
  (FEAT-01's Redis), applied before routing.
- **Error-envelope passthrough:** upstream error envelopes (`{ success:false,
  error:{ code, message, fields? } }`) are returned verbatim — the gateway never
  re-wraps them. It synthesizes an envelope only when an upstream is unreachable
  (`502`/`503`) or when auth fails at the gateway itself.
- **Aggregated `/health`:** the gateway fans out to every service's
  `/health/ready` and reports an overall status plus per-service results
  (`503` if any service is down).
- **Aggregated Swagger:** the gateway serves a combined API doc at `/api/docs`,
  composed from each service's spec, presenting the unified `/api/v1` surface.
- **No DB of its own:** the gateway holds no Postgres pool and owns no tables; its
  only stateful dependency is Redis (rate-limit/trace state).
- Out of scope: domain endpoints behind each prefix (owned by each service's later
  feature); synchronous service-to-service calls (events-first per the contract);
  any new shared-contracts schema.

## Database tables

None. The gateway is stateless aside from Redis; it owns no Postgres database.

## Events emitted / consumed

None. The gateway is a routing/auth layer — it neither publishes nor consumes
Kafka domain events.

## Acceptance criteria

- [ ] All public traffic flows through the gateway under `/api/v1`; the 6 services
      are unreachable directly from outside the compose network.
- [ ] Path-prefix routing forwards each prefix to the correct upstream per the
      table above (`/auth|/profile|… → identity`, `/messages → message`,
      `/notifications → notification`, `/payments|/invoices → payment`,
      `/audit → audit`, `/analytics → analytic`), resolved via the env/DNS
      service-registry (no hardcoded host:port).
- [ ] A valid access JWT is verified once at the gateway, which injects
      `x-user-id` + `x-roles` downstream and strips any client-supplied copies;
      a missing/invalid token on a protected prefix returns a `401`/`403`
      envelope without proxying.
- [ ] Public prefixes (health, login/register, webhooks) bypass gateway auth.
- [ ] `x-request-id` / `x-trace-id` are generated (or reused) on ingress,
      forwarded upstream, and visible in the gateway's `pino` logs.
- [ ] cors, helmet, and the Redis-backed rate-limiter are applied before routing;
      over-limit requests get a `429` envelope.
- [ ] An upstream error envelope is returned to the client byte-for-byte unchanged;
      the gateway synthesizes an envelope only on upstream-unreachable
      (`502`/`503`) or gateway-auth failure.
- [ ] `GET /health` on the gateway aggregates every service's `/health/ready` and
      returns `503` if any service is down, with per-service detail.
- [ ] Aggregated Swagger renders at `/api/docs` showing the unified `/api/v1`
      surface.
- [ ] Lint, typecheck, native build, and tests pass.

## Tasks

<!-- Left for /parse-features to decompose. Kit-only: the pipeline builds the
     service-registry, proxy routing, central JWT verify + identity-header
     injection, request/trace-id propagation, cors/helmet/rate-limit, error
     passthrough, aggregated /health, and aggregated Swagger on the FEAT-01
     gateway skeleton. -->
