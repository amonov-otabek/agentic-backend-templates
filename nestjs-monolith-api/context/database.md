# Database Context

HARD CONTRACT: the schema this app builds. Feature files reference their tables from this
file; `/review` checks migrations and models against it (gate 7). A change here is a
developer decision, made before the code changes.

> Fill the TBD parts before the first feature that owns a table is built. Each feature's
> `## Contract` names its tables; their columns live here, once.

## Engine and tooling

- Engine: TBD (version)
- Migrations: TBD (tool, folder per `architecture.md`; numbered, forward-only, idempotent)
- Seeds: TBD

## Conventions

- Primary keys: TBD (e.g. UUID)
- Timestamps: TBD (e.g. `created_at` / `updated_at`, timezone-aware)
- Soft delete: TBD (e.g. `deleted_at`)
- Naming: snake_case tables (plural) and columns; FK columns `<table_singular>_id`
- Money: TBD (e.g. integer minor units + currency code)

## Tables by feature

One `### NN <module>` per feature, in feature order:

```
### NN <module>

| Table | Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- | --- |
```

## Integrity rules (HARD)

Constraints the code must never break (uniqueness, foreign keys, status transitions,
locking for availability/stock, cascade behaviour): TBD.

## Migrations log

Dated, newest first: what changed and which feature asked for it.
